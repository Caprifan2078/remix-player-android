package app.remix.player

import java.text.Normalizer
import java.util.Locale

/** Matches existing lyric lines to unique, ordered runs of observed word onsets.
 * Does not synthesize timing for unrecognized words or choose between repeated choruses. */
internal object AutoLyricAlignment {
    private const val MAX_MS=86_400_000L
    private val tokens=Regex("\\S+")
    private val nonletters=Regex("[^\\p{L}\\p{N}]+")
    data class Result(val raw:String,val words:Int,val lines:Int,val wordLevel:Boolean)
    private fun key(s:String)=nonletters.replace(Normalizer.normalize(s,Normalizer.Form.NFKC).lowercase(Locale.ROOT).replace('ё','е'),"")
    private data class Prepared(val rows:List<String>,val keys:List<List<String>>,val observed:List<String>,val starts:Map<String,List<Int>>,val total:Int,val legacyCost:Long)
    fun align(reference:List<String>,heard:List<LyricSync.MeasuredWord>,duration:Long):Result? {
        if(duration !in 1..MAX_MS||reference.size !in 1..1000||heard.size !in 1..20000||reference.sumOf{it.length.toLong()}>150000||heard.sumOf{it.text.length.toLong()}>500000)return null
        if(heard.any{it.ms !in 0..duration}||heard.zipWithNext().any{(a,b)->a.ms>b.ms})return null
        val rows=reference.filter{it.isNotBlank()}
        val keys=rows.map{row->tokens.findAll(row).map{key(it.value)}.filter{it.isNotEmpty()}.toList()}
        val total=keys.sumOf{it.size}
        if(total !in 5..8000||keys.any{it.isEmpty()||it.size>200})return null
        val wantedStarts=keys.map{it.first()}.toHashSet()
        val positions=HashMap<String,MutableList<Int>>()
        val observed=heard.mapIndexed{i,w->
            if(i%256==0&&Thread.currentThread().isInterrupted)throw InterruptedException()
            key(w.text).also{if(it in wantedStarts)positions.getOrPut(it){ArrayList()}.add(i)}
        }
        val prepared=Prepared(rows,keys,observed,positions,total,total*1L*heard.size)
        // Only the selected words need strictly increasing timestamps; Session.mark checks them.
        return match(prepared,heard,duration,false)?:match(prepared,heard,duration,true)?:match(prepared,heard,duration,true,true)?:match(prepared,heard,duration,true,true,true)
    }
    data class MeasuredPhrase(val ms:Long,val text:String)
    /** Fallback when ASR reports real segment onsets but no word timestamps.
     * Match only complete phrases, optionally joined from at most four consecutive
     * segments. Never place a line inside a segment or guess missing word timings. */
    fun alignPhrases(reference:List<String>,heard:List<MeasuredPhrase>,duration:Long):Result?{
        if(duration !in 1..MAX_MS||reference.size !in 1..1000||heard.size !in 1..4000||
            reference.sumOf{it.length.toLong()}>150000||heard.sumOf{it.text.length.toLong()}>200000)return null
        if(heard.any{it.ms !in 0..duration}||heard.zipWithNext().any{(a,b)->a.ms>=b.ms})return null
        fun words(s:String)=tokens.findAll(s).map{key(it.value)}.filter{it.isNotEmpty()}.toList()
        val rows=reference.filter{it.isNotBlank()}
        val wanted=rows.map(::words);val observed=heard.map{words(it.text)}
        if(wanted.sumOf{it.size} !in 5..8000||wanted.any{it.isEmpty()||it.size>200}||rows.size*1L*heard.size>4_000_000L)return null
        data class Candidate(val start:Int,val end:Int,val count:Int,val previous:Candidate?)
        var previous=emptyList<Candidate>();var allocated=0
        for((i,line) in wanted.withIndex()){
            val next=ArrayList<Candidate>();var p=0;var paths=0;var unique:Candidate?=null
            for(start in observed.indices){
                if(start%128==0&&Thread.currentThread().isInterrupted)throw InterruptedException()
                while(p<previous.size&&previous[p].end<start){
                    val entry=previous[p++];unique=if(paths==0&&entry.count==1)entry else null
                    paths=minOf(2,paths+entry.count)
                }
                if(i>0&&paths==0||observed[start].firstOrNull()!=line.first())continue
                var used=0
                for(end in start..minOf(start+3,observed.lastIndex)){
                    if(observed[end].isEmpty()||end>start&&heard[end].ms-heard[end-1].ms>8000L)break
                    if(heard[end].ms-heard[start].ms>minOf(60_000L,line.size*4000L))break
                    val part=observed[end]
                    if(used+part.size>line.size||part.indices.any{k->part[k]!=line[used+k]})break
                    used+=part.size
                    if(used==line.size){
                        if(++allocated>100000)return null
                        next.add(Candidate(start,end,if(i==0)1 else paths,unique));break
                    }
                }
            }
            if(next.isEmpty())return null
            previous=next.sortedBy{it.end}
        }
        if(previous.sumOf{it.count}!=1)return null
        var item:Candidate?=previous.single{it.count==1};val starts=ArrayList<Int>()
        while(item!=null){starts.add(item.start);item=item.previous}
        if(starts.size!=rows.size)return null
        starts.reverse()
        val raw=rows.indices.joinToString("\n"){i->"["+LyricSync.stamp(heard[starts[i]].ms)+"]"+rows[i]}
        return Result(raw,0,rows.size,false)
    }
    private fun nearInterior(wanted:List<String>,observed:List<String>,start:Int,span:Int):Boolean{
        val n=wanted.size-2;val m=span-2
        if(kotlin.math.abs(n-m)>2)return false
        // Banded edit distance, tiny scratch arrays only for candidates whose
        // first and final words both match. Avoid quadratic full-song alignment.
        var prev=IntArray(m+1){if(it<=2)it else 3}
        var next=IntArray(m+1){3}
        for(i in 1..n){
            java.util.Arrays.fill(next,3)
            if(i<=2)next[0]=i
            for(j in maxOf(1,i-2)..minOf(m,i+2)){
                next[j]=minOf(3,prev[j]+1,next[j-1]+1,prev[j-1]+if(wanted[i]==observed[start+j])0 else 1)
            }
            val swap=prev;prev=next;next=swap
        }
        return prev[m]<=2
    }
    private fun match(input:Prepared,heard:List<LyricSync.MeasuredWord>,duration:Long,approximate:Boolean,allowGap:Boolean=false,longLine:Boolean=false):Result? {
        val rows=input.rows;val keys=input.keys;val observed=input.observed;val total=input.total
        // For long transcripts the old dense cost estimate rejected even a unique
        // exact match. Permit sparse indexed candidates, but cap the extra work.
        var extraBudget=12_000_000L
        // Bound memory to the actual exact matches, not a dense word-by-word matrix.
        data class Candidate(val start:Int,val end:Int,val count:Int,val previous:Candidate?)
        var previous=emptyList<Candidate>()
        var allocated=0
        for((i,wanted) in keys.withIndex()){
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            val next=ArrayList<Candidate>()
            var p=0;var paths=0;var unique:Candidate?=null
            val spans=if(longLine&&wanted.size>=10)intArrayOf(wanted.size-2,wanted.size-1,wanted.size,wanted.size+1,wanted.size+2)
                else if(allowGap&&wanted.size>=6)intArrayOf(wanted.size-1,wanted.size,wanted.size+1)else intArrayOf(wanted.size)
            val starts=input.starts[wanted[0]].orEmpty()
            if(input.legacyCost>12_000_000L){
                // Conservative upper bound for comparisons and the tiny edit band.
                extraBudget-=starts.size.toLong()*wanted.size*spans.size*(if(longLine)6 else 2)
                if(extraBudget<0)return null
            }
            for((candidate,start) in starts.withIndex()){
                if(candidate%128==0&&Thread.currentThread().isInterrupted)throw InterruptedException()
                if(start>heard.size-spans[0])break
                while(p<previous.size&&previous[p].end<start){
                    val entry=previous[p++]
                    unique=if(paths==0&&entry.count==1)entry else null
                    paths=minOf(2,paths+entry.count)
                }
                if(i>0&&paths==0)continue
                for(span in spans){
                    val end=start+span-1
                    if(end>=heard.size)continue
                    if(longLine&&wanted.size>=10){
                        // For fast long lines allow at most two interior edits with
                        // both ends anchored. Return measured LINE onsets only.
                        if(observed[end]!=wanted.last()||!nearInterior(wanted,observed,start,span))continue
                    }else if(span==wanted.size){
                        val exact=wanted.indices.all{k->observed[start+k]==wanted[k]}
                        if(!exact&&(!approximate||wanted.size<5||observed[end]!=wanted.last()||
                            wanted.indices.count{k->observed[start+k]==wanted[k]}*5<wanted.size*4))continue
                    }else{
                        // Anchor both ends; accept a single interior insertion or deletion only.
                        if(observed[end]!=wanted.last())continue
                        var a=0;var b=0;var skips=0
                        while(a<wanted.size&&b<span){
                            if(wanted[a]==observed[start+b]){a++;b++}
                            else{
                                if(++skips>1)break
                                if(span<wanted.size)a++ else b++
                            }
                        }
                        if(skips!=1||a!=wanted.size||b!=span)continue
                    }
                    if(heard[end].ms-heard[start].ms>minOf(60_000L,wanted.size*4000L))continue
                    if((start+1..end).any{k->heard[k].ms-heard[k-1].ms>8000L})continue
                    if(++allocated>100000)return null
                    next.add(Candidate(start,end,if(i==0)1 else paths,unique))
                }
            }
            if(next.isEmpty())return null
            previous=if(allowGap)next.sortedBy{it.end}else next
        }
        if(previous.sumOf{it.count}!=1)return null
        var match:Candidate?=previous.single{it.count==1}
        val selected=ArrayList<Candidate>()
        while(match!=null){selected.add(match);match=match.previous}
        if(selected.size!=rows.size)return null
        selected.reverse()
        if(approximate){
            // Equal ASR word timestamps are valid evidence for a line, not for individual word timing.
            if(selected.zipWithNext().any{(a,b)->heard[a.start].ms>=heard[b.start].ms})return null
            val raw=rows.indices.joinToString("\n"){i->"["+LyricSync.stamp(heard[selected[i].start].ms)+"]"+rows[i]}
            return Result(raw,0,rows.size,false)
        }
        val session=LyricSync.Session(rows,duration)
        for(c in selected)for(k in c.start..c.end)if(!session.mark(heard[k].ms))return null
        val raw=session.build()?:return null
        return Result(raw,total,rows.size,true)
    }
}
