package app.remix.player

import kotlin.math.*

/** Bounded CTC Viterbi decoder. Experimental scores, not calibrated confidence. */
internal object CtcAcousticAlignment {
    data class Word(val start:Int,val end:Int,val support:Double)
    data class Result(val words:List<Word>,val support:Double)
    private fun normalization(logits:Array<FloatArray>,blank:Int,delimiter:Int):DoubleArray?{
        if(Thread.currentThread().isInterrupted)throw InterruptedException()
        val t=logits.size;val v=logits.firstOrNull()?.size?:return null
        if(t !in 1..1600||v !in 2..128||blank !in 0 until v||delimiter !in 0 until v||delimiter==blank||
            logits.any{it.size!=v||it.any{k->!k.isFinite()}})return null
        return DoubleArray(t){i->val row=logits[i];val m=row.maxOrNull()!!.toDouble();m+ln(row.sumOf{exp(it-m)})}
    }
    fun align(logits:Array<FloatArray>,words:List<IntArray>,blank:Int=0,delimiter:Int=4):Result?{
        val norm=normalization(logits,blank,delimiter)?:return null
        return alignPrepared(logits,words,blank,delimiter,norm)
    }
    private fun alignPrepared(logits:Array<FloatArray>,words:List<IntArray>,blank:Int,delimiter:Int,norm:DoubleArray):Result?{
        val t=logits.size;val v=logits.firstOrNull()?.size?:return null
        if(words.isEmpty()||words.size>200||words.sumOf{it.size.toLong()}+words.size-1>t||
            words.any{it.isEmpty()||it.any{k->k !in 0 until v||k==blank||k==delimiter}})return null
        val target=ArrayList<Int>();val indices=ArrayList<IntRange>()
        for(w in words){if(target.isNotEmpty())target.add(delimiter);val start=target.size;w.forEach{target.add(it)};indices.add(start until target.size)}
        val n=target.size*2+1
        if(target.size+target.zipWithNext().count{it.first==it.second}>t||n.toLong()*t>4_000_000L)return null
        val states=IntArray(n){if(it%2==0)blank else target[it/2]}
        val trace=ByteArray(t*n);var previous=DoubleArray(n){Double.NEGATIVE_INFINITY};var next=previous.copyOf()
        val canSkip=BooleanArray(n){j->j>1&&states[j]!=blank&&states[j]!=states[j-2]}
        previous[0]=logits[0][blank]-norm[0];previous[1]=logits[0][states[1]]-norm[0]
        // Each frame advances at most two states. A state outside these bounds
        // is either unreachable from the start or cannot reach the end in time.
        var prevLo=0;var prevHi=1
        for(i in 1 until t){
            if(i%32==0&&Thread.currentThread().isInterrupted)throw InterruptedException()
            val lo=maxOf(0,n-2-2*(t-1-i));val hi=minOf(n-1,2*i+1)
            if(lo>hi)return null
            val row=logits[i];val offset=i*n;val logNorm=norm[i]
            // Bounds grow by at most two states per frame. Reset just the
            // adjacent stale cells instead of testing three ranges per state.
            for(j in maxOf(0,prevLo-2) until prevLo)previous[j]=Double.NEGATIVE_INFINITY
            for(j in prevHi+1..minOf(n-1,prevHi+2))previous[j]=Double.NEGATIVE_INFINITY
            for(j in lo..hi){
                var best=previous[j];var step=0
                if(j>0&&previous[j-1]>best){best=previous[j-1];step=1}
                if(canSkip[j]&&previous[j-2]>best){best=previous[j-2];step=2}
                trace[offset+j]=step.toByte();next[j]=best+row[states[j]]-logNorm
            }
            val swap=previous;previous=next;next=swap;prevLo=lo;prevHi=hi
        }
        if(Thread.currentThread().isInterrupted)throw InterruptedException()
        var state=if(previous[n-1]>=previous[n-2])n-1 else n-2
        if(!previous[state].isFinite())return null
        val starts=IntArray(target.size){t};val ends=IntArray(target.size);val peaks=DoubleArray(target.size){Double.NEGATIVE_INFINITY}
        for(i in t-1 downTo 0){
            if(state%2==1){val k=state/2;starts[k]=i;ends[k]=maxOf(ends[k],i+1);peaks[k]=maxOf(peaks[k],logits[i][target[k]]-norm[i])}
            if(i>0)state-=trace[i*n+state].toInt()
        }
        if(state !in 0..1||starts.any{it==t})return null
        val result=indices.map{r->Word(starts[r.first],ends[r.last],exp(r.map{peaks[it]}.average()))}
        return Result(result,exp(indices.flatMap{r->r.map{peaks[it]}}.average()))
    }
    /** Strict experimental rejection. Never equate a forced path with correct text. */
    fun propose(logits:Array<FloatArray>,words:List<IntArray>):Result?{
        if(words.size<3||words.indices.all{words[it].contentEquals(words[words.lastIndex-it])})return null
        val norm=normalization(logits,0,4)?:return null
        val right=alignPrepared(logits,words,0,4,norm)?:return null
        // No second pass if the positive reference is already below the gate.
        if(right.support<.60||right.words.any{it.support<.35})return null
        val wrong=alignPrepared(logits,words.reversed(),0,4,norm)?:return null
        return right.takeIf{it.support>=.60&&it.words.all{w->w.support>=.35}&&it.support-wrong.support>=.20}
    }
}
