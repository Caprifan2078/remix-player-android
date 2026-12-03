package app.remix.player

import java.text.Normalizer
import java.util.Locale

/** Local phrase search. KMP keeps scanning linear even for repetitive transcripts.
 * Timestamps come from the stored recording, never from estimated reading speed. */
internal object TranscriptSearch {
    data class Hit(val line:Int,val ms:Long?,val excerpt:String)
    data class Result(val total:Int,val hits:List<Hit>)
    private data class Position(val line:Int,val ms:Long?,val text:String,val start:Int,val end:Int)
    private val token=Regex("[\\p{L}\\p{N}\\p{M}]+")
    private fun key(value:String)=Normalizer.normalize(value,Normalizer.Form.NFKC).lowercase(Locale.ROOT).replace('ё','е')
    fun search(raw:String,query:String,limit:Int=50,offset:Int=0):Result {
        require(raw.length<=LyricDocument.MAX_CHARS){"Текст превышает допустимый размер"}
        require(query.length<=200&&limit in 1..100&&offset in 0..LyricDocument.MAX_CHARS){"Слишком длинный запрос"}
        val wanted=token.findAll(query).map{key(it.value)}.toList()
        require(wanted.size in 1..32){"Введите от 1 до 32 слов"}
        val prefix=IntArray(wanted.size)
        for(i in 1 until wanted.size){var j=prefix[i-1];while(j>0&&wanted[i]!=wanted[j])j=prefix[j-1];if(wanted[i]==wanted[j])j++;prefix[i]=j}
        val recent=arrayOfNulls<Position>(wanted.size);var cursor=0;var matched=0;var total=0;var scanned=0
        val hits=ArrayList<Hit>(limit)
        fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException()}
        fun excerpt(a:Position,b:Position):String {
            if(a.line==b.line){val start=(a.start-45).coerceAtLeast(0);val end=(b.end+75).coerceAtMost(a.text.length);return (if(start>0)"…" else "")+a.text.substring(start,end).take(240)+(if(end<a.text.length||end-start>240)"…" else "")}
            return a.text.substring((a.start-30).coerceAtLeast(0)).take(120)+" / "+b.text.take((b.end+45).coerceAtMost(120))
        }
        fun scan(text:String,line:Int,ms:Long?,words:List<WordLyrics.Word> = emptyList()){
            cancelled();var spanIndex=0;var previousEnd=0
            for(m in token.findAll(text)){
                if(++scanned%256==0)cancelled()
                val k=key(m.value)
                while(spanIndex<words.size&&words[spanIndex].end<=m.range.first)spanIndex++
                val span=words.getOrNull(spanIndex)
                // A marker belongs to the first complete token in its measured span only.
                // Later words in the span have no independently measured onset.
                val measured=span?.takeIf{it.start>=previousEnd&&it.start<=m.range.first&&m.range.last<it.end}?.ms
                previousEnd=m.range.last+1
                recent[cursor]=Position(line,measured?:ms,text,m.range.first,previousEnd);cursor=(cursor+1)%recent.size
                while(matched>0&&wanted[matched]!=k)matched=prefix[matched-1]
                if(wanted[matched]==k)matched++
                if(matched==wanted.size){
                    total++
                    if(total>offset&&hits.size<limit){val start=recent[cursor]!!;val end=recent[(cursor+recent.size-1)%recent.size]!!;hits.add(Hit(start.line,start.ms,excerpt(start,end)))}
                    matched=prefix[matched-1]
                }
            }
        }
        cancelled()
        val timed=Lrc.parse(raw)
        if(timed.isEmpty())raw.lineSequence().forEachIndexed{i,line->scan(line,i+1,null)}
        else timed.forEachIndexed{i,line->val parsed=WordLyrics.parse(line);scan(parsed.text,i+1,line.ms,parsed.words)}
        cancelled();return Result(total,hits)
    }
}
