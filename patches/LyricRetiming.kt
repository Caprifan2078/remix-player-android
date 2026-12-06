package app.remix.player

import kotlin.math.roundToLong

/** Two measured anchors for the same recording structure. Never guesses a tempo from the filename. */
internal object LyricRetiming {
    data class Anchor(val originalMs:Long,val measuredMs:Long)
    private val line=Regex("\\[(\\d{1,3}):([0-5]\\d)(?:[.:](\\d{1,3}))?]")
    private val word=Regex("<(\\d{1,3}):([0-5]\\d)(?:[.:](\\d{1,3}))?>")
    private val offset=Regex("(?i)\\[offset:\\s*([+-]?\\d+)\\s*]")
    private const val LIMIT=59_999_999L
    fun scale(a:Anchor,b:Anchor,duration:Long):Double? {
        if(duration !in 1..LIMIT||a.originalMs !in 0..LIMIT||b.originalMs !in 0..LIMIT||a.measuredMs !in 0..duration||b.measuredMs !in 0..duration)return null
        if(b.originalMs-a.originalMs<5000||b.measuredMs<=a.measuredMs)return null
        return ((b.measuredMs-a.measuredMs).toDouble()/(b.originalMs-a.originalMs)).takeIf{it in .5..2.0}
    }
    fun apply(raw:String,a:Anchor,b:Anchor,duration:Long):String? {
        val factor=scale(a,b,duration)?:return null
        if(raw.length !in 1..200_000)return null
        var offsetRow=-1;var shift=0L
        val rows=raw.lineSequence().toList()
        for((i,row) in rows.withIndex()){
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            val trimmed=row.trim()
            if(!trimmed.startsWith("[offset:",true))continue
            if(offsetRow>=0)return null
            shift=offset.matchEntire(trimmed)?.groupValues?.get(1)?.toLongOrNull()?.takeIf{it in -LIMIT..LIMIT}?:return null
            offsetRow=i
        }
        var invalid=false;val originals=HashSet<Long>();val mapped=HashMap<Long,Long>()
        fun transform(m:MatchResult,open:String,close:String,isLine:Boolean):String {
            val base=m.groupValues[1].toLong()*60000+m.groupValues[2].toLong()*1000+m.groupValues[3].padEnd(3,'0').toLong()
            val old=base+shift
            if(old !in 0..LIMIT){invalid=true;return m.value}
            val next=a.measuredMs+((old-a.originalMs)*factor).roundToLong()
            if(next !in 0..duration){invalid=true;return m.value}
            if(isLine)originals.add(old)
            if(mapped.putIfAbsent(next,old)?.let{it!=old}==true){invalid=true;return m.value}
            return open+LyricSync.stamp(next)+close
        }
        val result=rows.asSequence().mapIndexed{index,row->
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            if(index==offsetRow)return@mapIndexed ""
            val first=line.find(row)
            if(first==null||row.substring(0,first.range.first).isNotBlank())row
            else{
                var end=first.range.first;val prefix=StringBuilder(row.substring(0,end))
                while(true){val tag=line.find(row,end)?:break;if(tag.range.first!=end)break;prefix.append(transform(tag,"[","]",true));end=tag.range.last+1}
                prefix.append(word.replace(row.substring(end)){transform(it,"<",">",false)}).toString()
            }
        }.joinToString("\n")
        if(invalid||a.originalMs !in originals||b.originalMs !in originals)return null
        return result
    }
}
