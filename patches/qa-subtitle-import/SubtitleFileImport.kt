package app.remix.player

import java.util.Locale

/** Import sequential subtitle cues into the existing enhanced LRC representation.
 * Start timestamps are preserved; LRC does not represent an independent cue end. */
internal object SubtitleFileImport {
    enum class Format { TEXT, SRT, VTT }
    data class Imported(val raw:String,val format:Format,val cues:Int=0,val wordMarkers:Int=0)
    private val clock=Regex("(?:(\\d{1,2}):)?([0-5]\\d):([0-5]\\d)([.,])(\\d{3})")
    private val lineTag=Regex("\\[\\d{1,4}:\\d{2}(?:[.:]\\d{1,3})?]")
    private val wordTag=Regex("<\\d{1,4}:\\d{2}(?:[.:]\\d{1,3})?>")
    private val style=Regex("</?(?:b|i|u|c(?:\\.[A-Za-z0-9_-]+)*)>",RegexOption.IGNORE_CASE)
    private val angle=Regex("<[^<>\\r\\n]*>")
    private val entity=Regex("&(?:amp|lt|gt|nbsp|lrm|rlm|quot|apos);")
    private fun time(raw:String,format:Format):Long? {
        val m=clock.matchEntire(raw)?:return null
        if(format==Format.SRT&&(m.groupValues[1].isEmpty()||m.groupValues[4]!=","))return null
        if(format==Format.VTT&&m.groupValues[4]!=".")return null
        return ((m.groupValues[1].toLongOrNull()?:0)*3600000+m.groupValues[2].toLong()*60000+m.groupValues[3].toLong()*1000+m.groupValues[5].toLong()).takeIf{it in 0..Lrc.MAX_MS}
    }
    private fun unescape(text:String)=entity.replace(text){m->when(m.value){"&amp;"->"&";"&lt;"->"<";"&gt;"->">";"&nbsp;"->" ";"&lrm;"->"\u200e";"&rlm;"->"\u200f";"&quot;"->"\"";else->"'"}}
    private fun validText(text:String)=!lineTag.containsMatchIn(text)&&!wordTag.containsMatchIn(text)&&!text.contains("-->")&&!text.contains("[offset:",ignoreCase=true)
    private fun fail():Nothing=throw IllegalArgumentException("Некорректные или неподдерживаемые субтитры SRT/VTT")
    fun decode(bytes:ByteArray,name:String?=null,mime:String?=null,durationMs:Long?=null):Imported {
        val text=LyricSync.decodeTextFile(bytes)?:throw IllegalArgumentException("Нужен корректный файл LRC, TXT, SRT или VTT")
        val lines=text.lines();val first=lines.first().trim();val lower=name.orEmpty().lowercase(Locale.ROOT)
        val header=first=="WEBVTT"||first.startsWith("WEBVTT ")||first.startsWith("WEBVTT\t")
        val format=when{
            header||lower.endsWith(".vtt")||mime=="text/vtt"->Format.VTT
            lower.endsWith(".srt")||mime=="application/x-subrip"||first.contains("-->")&&first.firstOrNull()?.isDigit()==true||first.all{it.isDigit()}&&lines.getOrNull(1)?.contains("-->")==true->Format.SRT
            else->return Imported(text,Format.TEXT)
        }
        if(format==Format.VTT&&!header)fail()
        var cursor=0
        if(format==Format.VTT){
            cursor=1
            while(cursor<lines.size&&lines[cursor].isNotBlank()){
                // Timestamp maps change the time origin; reject rather than misalign local audio.
                if(lines[cursor].contains("-->")||lines[cursor].startsWith("X-TIMESTAMP-MAP",true))fail()
                cursor++
            }
        }
        val out=StringBuilder();var count=0;var words=0;var previousEnd=-1L
        while(cursor<lines.size){
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            while(cursor<lines.size&&lines[cursor].isBlank())cursor++
            if(cursor>=lines.size)break
            val blockStart=cursor
            while(cursor<lines.size&&lines[cursor].isNotBlank())cursor++
            val block=lines.subList(blockStart,cursor)
            if(format==Format.VTT&&(block[0]=="NOTE"||block[0].startsWith("NOTE ")||block[0].startsWith("NOTE\t")||block[0]=="STYLE"||block[0]=="REGION"))continue
            val timingIndex=if(block[0].contains("-->"))0 else 1
            if(timingIndex==1&&format==Format.SRT&&(!block[0].trim().all{it.isDigit()}||block[0].isBlank()))fail()
            if(block.size<=timingIndex+1)fail()
            val parts=block[timingIndex].trim().split(Regex("\\s+-->\\s+"),limit=2)
            if(parts.size!=2)fail()
            val right=parts[1].split(Regex("\\s+"),limit=2)
            if(format==Format.SRT&&right.size!=1)fail()
            val start=time(parts[0],format)?:fail();val end=time(right[0],format)?:fail()
            if(start<previousEnd||end<=start||durationMs?.let{it>0&&end>it}==true)fail()
            val payload=style.replace(block.drop(timingIndex+1).joinToString(" "){it.trim()},"")
            val line=StringBuilder();var at=0;var last=start;var markers=0;var needText=false
            for(m in angle.findAll(payload)){
                val fragment=unescape(payload.substring(at,m.range.first))
                if(!validText(fragment)||needText&&fragment.isBlank())fail()
                line.append(fragment)
                if(format!=Format.VTT)fail()
                val stamp=time(m.value.substring(1,m.value.length-1),Format.VTT)?:fail()
                if(stamp<=last||stamp>=end)fail()
                line.append('<').append(LyricSync.stamp(stamp)).append('>');last=stamp;markers++;needText=true;at=m.range.last+1
            }
            val tail=unescape(payload.substring(at));if(!validText(tail)||needText&&tail.isBlank())fail();line.append(tail)
            if(line.isBlank())fail()
            if(count>0)out.append('\n')
            out.append('[').append(LyricSync.stamp(start)).append(']').append(line)
            if(out.length>150000||++count>=1000)fail()
            words+=markers;previousEnd=end
        }
        if(count==0)fail()
        return Imported(out.toString(),format,count,words)
    }
}
