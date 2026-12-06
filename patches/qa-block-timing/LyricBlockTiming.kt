package app.remix.player

import kotlin.math.roundToLong

/** Local retiming of a contiguous block in a uniquely timed LRC document. */
internal object LyricBlockTiming {
    private val line=Regex("\\[(\\d{1,3}):([0-5]\\d)(?:[.:](\\d{1,3}))?]")
    private val word=Regex("<(\\d{1,3}):([0-5]\\d)(?:[.:](\\d{1,3}))?>")
    private val offset=Regex("(?i)\\[offset:\\s*([+-]?\\d+)\\s*]")
    private const val LIMIT=59_999_999L
    private fun time(m:MatchResult)=m.groupValues[1].toLong()*60000+m.groupValues[2].toLong()*1000+m.groupValues[3].padEnd(3,'0').toLong()
    fun scale(a:LyricRetiming.Anchor,b:LyricRetiming.Anchor,duration:Long):Double? {
        if(duration !in 1..LIMIT||a.originalMs !in 0..LIMIT||b.originalMs !in 0..LIMIT||a.measuredMs !in 0..duration||b.measuredMs !in 0..duration)return null
        if(b.originalMs-a.originalMs<250||b.measuredMs<=a.measuredMs)return null
        return ((b.measuredMs-a.measuredMs).toDouble()/(b.originalMs-a.originalMs)).takeIf{it in .25..4.0}
    }
    fun apply(raw:String,a:LyricRetiming.Anchor,b:LyricRetiming.Anchor,duration:Long):String? {
        val factor=scale(a,b,duration)?:return null
        if(raw.length !in 1..150_000||raw.count{it=='\n'}>=1000)return null
        var metadata:Long?=null
        for(text in raw.lineSequence()){
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            val trimmed=text.trim()
            if(!trimmed.startsWith("[offset:",true))continue
            if(metadata!=null)return null
            metadata=offset.matchEntire(trimmed)?.groupValues?.get(1)?.toLongOrNull()?.takeIf{it in -LIMIT..LIMIT}?:return null
        }
        val shift=metadata?:0L
        data class Row(val index:Int,val tag:MatchResult,val words:List<MatchResult>,val start:Long,val end:Long)
        val lines=raw.split('\n').toMutableList();val rows=ArrayList<Row>()
        for((i,text) in lines.withIndex()){
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            val tags=line.findAll(text).toList();val words=word.findAll(text).toList()
            if(tags.isEmpty()){
                if(words.isNotEmpty()||Regex("\\[\\d{1,3}:\\d").containsMatchIn(text))return null
                continue
            }
            // Multi-start lines and unsorted documents require explicit expansion, not silent mutation.
            if(tags.size!=1||text.substring(0,tags[0].range.first).isNotBlank()||text.substring(tags[0].range.last+1).isBlank())return null
            val start=time(tags[0])+shift
            if(start !in 0..duration||rows.lastOrNull()?.let{it.end>=start}==true)return null
            var end=start
            for(w in words){
                val t=time(w)+shift
                if(t !in end..duration||w.range.first<=tags[0].range.last)return null
                end=t
            }
            // Reject malformed angle-bracket time-like markers rather than leaving stale times.
            if(Regex("<\\d{1,3}:\\d").findAll(text).count()!=words.size)return null
            rows.add(Row(i,tags[0],words,start,end))
        }
        val first=rows.indexOfFirst{it.start==a.originalMs};val last=rows.indexOfFirst{it.start==b.originalMs}
        if(first<0||last<=first)return null
        fun map(ms:Long):Long?=(a.measuredMs+((ms-a.originalMs)*factor).roundToLong()).takeIf{it in 0..duration&&it-shift in 0..LIMIT}
        val end=map(rows[last].end)?:return null
        if(first>0&&rows[first-1].end>=a.measuredMs||last<rows.lastIndex&&end>=rows[last+1].start)return null
        var prior:Long?=null
        for(i in first..last){
            val r=rows[i];val next=map(r.start)?:return null
            if(prior?.let{it>=next}==true)return null
            var lastWord=next;var oldWord=r.start
            val text=lines[r.index];val out=StringBuilder();var cursor=0
            for(m in listOf(r.tag)+r.words){
                val old=time(m)+shift;val at=map(old)?:return null
                if(at<lastWord||old>oldWord&&at==lastWord)return null
                out.append(text.substring(cursor,m.range.first)).append(if(m==r.tag)'[' else '<').append(LyricSync.stamp(at-shift)).append(if(m==r.tag)']' else '>')
                cursor=m.range.last+1;lastWord=at;oldWord=old
            }
            out.append(text.substring(cursor));lines[r.index]=out.toString();prior=lastWord
        }
        return lines.joinToString("\n")
    }
}
