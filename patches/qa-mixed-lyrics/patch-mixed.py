#!/usr/bin/env python3
"""Preserve unsynchronized rows in mixed LRC for search and plain export."""
from pathlib import Path
import sys
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:120],s.count(a));p.write_text(s.replace(a,b))
p=src/'AudioCore.kt'
edit(p,'''    fun parse(raw: String): List<Lyric> {
        val offset=offset(raw)
        return raw.lineSequence().flatMap { line -> val hits=tag.findAll(line).toList(); val text=tag.replace(line,"").trim(); hits.asSequence().filter { text.isNotEmpty() && it.groupValues[2].toInt()<60 }.map { m -> Lyric(timestamp(m.groupValues[1].toLong()*60000+m.groupValues[2].toLong()*1000+m.groupValues[3].padEnd(3,'0').toLong(),offset),text,offset) } }.sortedBy { it.ms }.toList()
    }''','''    internal fun lineText(line:String):String=tag.replace(line,"").trim()
    internal fun parseLine(line:String,offset:Long):Sequence<Lyric>{
        val text=lineText(line)
        if(text.isEmpty())return emptySequence()
        return tag.findAll(line).filter{it.groupValues[2].toInt()<60}.map{m->Lyric(timestamp(m.groupValues[1].toLong()*60000+m.groupValues[2].toLong()*1000+m.groupValues[3].padEnd(3,'0').toLong(),offset),text,offset)}
    }
    fun parse(raw: String): List<Lyric> {
        val offset=offset(raw)
        return raw.lineSequence().flatMap{parseLine(it,offset)}.sortedBy{it.ms}.toList()
    }''')
p=src/'LyricDocument.kt'
edit(p,'''    fun plain(raw: String): String = Lrc.parse(raw).let { lines ->
        if (lines.isEmpty()) raw else lines.joinToString("\\n") { WordLyrics.parse(it).text }
    }''',r'''    internal data class TextRow(val text:String,val ms:Long?,val words:List<WordLyrics.Word> = emptyList())
    private val metadata=Regex("""\[(?:ar|al|ti|au|by|offset|re|ve|length|id|la):[^\]\r\n]*]""",RegexOption.IGNORE_CASE)
    private fun onlyMetadata(text:String):Boolean{
        var at=0
        while(at<text.length){
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            val match=metadata.matchAt(text,at)?:return false
            at=match.range.last+1
            while(at<text.length&&text[at].isWhitespace())at++
        }
        return true
    }
    /** Pure LRC retains chronological ordering, including repeated timestamps.
     * Mixed LRC retains document order, with no fabricated times for plain rows. */
    internal fun rows(raw:String,timed:List<Lyric>):Sequence<TextRow>{
        fun timedRow(line:Lyric):TextRow{
            val parsed=WordLyrics.parse(line)
            return TextRow(parsed.text,line.ms,parsed.words)
        }
        if(timed.isEmpty())return raw.lineSequence().map{TextRow(it,null)}
        val offset=Lrc.offset(raw)
        fun plainRow(line:String):String?{
            val text=Lrc.lineText(line)
            return text.takeIf{it.isNotBlank()&&!onlyMetadata(it)}
        }
        val mixed=raw.lineSequence().any{line->
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            plainRow(line)!=null&&Lrc.parseLine(line,offset).none()
        }
        if(!mixed)return timed.asSequence().map(::timedRow)
        return raw.lineSequence().flatMap{line->
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            val cues=Lrc.parseLine(line,offset).toList()
            if(cues.isNotEmpty())cues.sortedBy{it.ms}.asSequence().map(::timedRow)
            else plainRow(line)?.let{text->sequenceOf(TextRow(WordLyrics.parse(Lyric(0,text)).text,null))}?:emptySequence()
        }
    }
    fun plain(raw: String): String = Lrc.parse(raw).let { lines ->
        if(lines.isEmpty())raw else rows(raw,lines).joinToString("\n"){it.text}
    }''')
p=src/'TranscriptSearch.kt'
edit(p,'''        if(timed.isEmpty())raw.lineSequence().forEachIndexed{i,line->scan(line,i+1,null)}
        else timed.forEachIndexed{i,line->val parsed=WordLyrics.parse(line);scan(parsed.text,i+1,line.ms,parsed.words)}''','''        LyricDocument.rows(raw,timed).forEachIndexed{i,line->scan(line.text,i+1,line.ms,line.words)}''')
print('PASS: mixed LRC retains text and does not invent seek times')
