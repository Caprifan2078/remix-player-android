package app.remix.player

import kotlin.math.*

/** Bounded CTC Viterbi decoder. Experimental scores, not calibrated confidence. */
internal object OldCtcAcousticAlignment {
    data class Word(val start:Int,val end:Int,val support:Double)
    data class Result(val words:List<Word>,val support:Double)
    fun align(logits:Array<FloatArray>,words:List<IntArray>,blank:Int=0,delimiter:Int=4):Result?{
        val t=logits.size;val v=logits.firstOrNull()?.size?:return null
        if(t !in 1..1600||v !in 2..128||blank !in 0 until v||delimiter !in 0 until v||delimiter==blank||
            words.isEmpty()||words.size>200||words.any{it.isEmpty()||it.any{k->k !in 0 until v||k==blank||k==delimiter}}||
            logits.any{it.size!=v||it.any{k->!k.isFinite()}})return null
        val target=ArrayList<Int>();val indices=ArrayList<IntRange>()
        for(w in words){if(target.isNotEmpty())target.add(delimiter);val start=target.size;w.forEach{target.add(it)};indices.add(start until target.size)}
        val n=target.size*2+1
        if(target.size+target.zipWithNext().count{it.first==it.second}>t||n.toLong()*t>4_000_000L)return null
        val states=IntArray(n){if(it%2==0)blank else target[it/2]}
        val trace=ByteArray(t*n);var previous=DoubleArray(n){Double.NEGATIVE_INFINITY};var next=previous.copyOf()
        val norm=DoubleArray(t){i->val row=logits[i];val m=row.maxOrNull()!!.toDouble();m+ln(row.sumOf{exp(it-m)})}
        previous[0]=logits[0][blank]-norm[0];previous[1]=logits[0][states[1]]-norm[0]
        for(i in 1 until t){
            if(i%32==0&&Thread.currentThread().isInterrupted)throw InterruptedException()
            for(j in 0 until n){
                var best=previous[j];var step=0
                if(j>0&&previous[j-1]>best){best=previous[j-1];step=1}
                if(j>1&&states[j]!=blank&&states[j]!=states[j-2]&&previous[j-2]>best){best=previous[j-2];step=2}
                trace[i*n+j]=step.toByte();next[j]=best+logits[i][states[j]]-norm[i]
            }
            val swap=previous;previous=next;next=swap
        }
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
        val right=align(logits,words)?:return null
        val wrong=align(logits,words.reversed())?:return null
        return right.takeIf{it.support>=.60&&it.words.all{w->w.support>=.35}&&it.support-wrong.support>=.20}
    }
}
