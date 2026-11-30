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
    fun align(reference:List<String>,heard:List<LyricSync.MeasuredWord>,duration:Long):Result? =
        match(reference,heard,duration,false)?:match(reference,heard,duration,true)
    private fun match(reference:List<String>,heard:List<LyricSync.MeasuredWord>,duration:Long,approximate:Boolean):Result? {
        if(duration !in 1..MAX_MS||reference.size !in 1..1000||heard.size !in 1..20000||reference.sumOf{it.length.toLong()}>150000)return null
        if(heard.any{it.ms !in 0..duration}||heard.zipWithNext().any{(a,b)->a.ms>=b.ms})return null
        val rows=reference.filter{it.isNotBlank()}
        val words=rows.map{tokens.findAll(it).toList()}
        val keys=words.map{row->row.map{key(it.value)}}
        val total=keys.sumOf{it.size}
        if(total<5||total>8000||keys.any{it.size>200||it.any(String::isEmpty)}||total*1L*heard.size>12_000_000L)return null
        val observed=heard.map{key(it.text)}
        // Bound memory to the actual exact matches, not a dense word-by-word matrix.
        data class Candidate(val start:Int,val end:Int,val count:Int,val previous:Candidate?)
        var previous=emptyList<Candidate>()
        var allocated=0
        for((i,wanted) in keys.withIndex()){
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            val next=ArrayList<Candidate>()
            var p=0;var paths=0;var unique:Candidate?=null
            for(start in 0..(heard.size-wanted.size)){
                while(p<previous.size&&previous[p].end<start){
                    val entry=previous[p++]
                    unique=if(paths==0&&entry.count==1)entry else null
                    paths=minOf(2,paths+entry.count)
                }
                if(i>0&&paths==0)continue
                if(observed[start]!=wanted[0])continue
                val exact=wanted.indices.all{k->observed[start+k]==wanted[k]}
                if(!exact){
                    // A substitution within a long line can establish its onset, not the
                    // timing of the misheard word. Require both outer words and >=80% exact.
                    if(!approximate||wanted.size<5||observed[start+wanted.lastIndex]!=wanted.last()||
                        wanted.indices.count{k->observed[start+k]==wanted[k]}*5<wanted.size*4)continue
                }
                val end=start+wanted.lastIndex
                // Reject a supposed line assembled across a long instrumental break.
                if(heard[end].ms-heard[start].ms>minOf(60_000L,wanted.size*4000L))continue
                if((start+1..end).any{k->heard[k].ms-heard[k-1].ms>8000L})continue
                if(++allocated>100000)return null
                next.add(Candidate(start,end,if(i==0)1 else paths,unique))
            }
            if(next.isEmpty())return null
            previous=next
        }
        if(previous.sumOf{it.count}!=1)return null
        var match:Candidate?=previous.single{it.count==1}
        val selected=ArrayList<Candidate>()
        while(match!=null){selected.add(match);match=match.previous}
        if(selected.size!=rows.size)return null
        selected.reverse()
        if(approximate){
            val raw=rows.indices.joinToString("\n"){i->"["+LyricSync.stamp(heard[selected[i].start].ms)+"]"+rows[i]}
            return Result(raw,0,rows.size,false)
        }
        val session=LyricSync.Session(rows,duration)
        for(c in selected)for(k in c.start..c.end)if(!session.mark(heard[k].ms))return null
        val raw=session.build()?:return null
        return Result(raw,total,rows.size,true)
    }
}
