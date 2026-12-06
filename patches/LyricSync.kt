package app.remix.player

import java.text.Normalizer
import java.util.Locale

/** Editing tools operate on measured media timestamps, never guessed word durations. */
internal object LyricSync {
    private const val MAX_MS=86_400_000L
    private val lineTag=Regex("\\[(\\d{1,4}):([0-5]\\d)(?:[.:](\\d{1,3}))?\\]")
    private val wordTag=Regex("<(\\d{1,4}):([0-5]\\d)(?:[.:](\\d{1,3}))?>")
    private val offsetTag=Regex("(?i)\\[offset:\\s*([+-]?\\d+)\\s*\\]")
    private val tokens=Regex("\\S+")
    private val punctuation=Regex("[^\\p{L}\\p{N}]+")
    /** Read local LRC/TXT files without lossy replacement characters. */
    fun decodeTextFile(bytes:ByteArray):String?{
        if(bytes.isEmpty()||bytes.size>600_000)return null
        fun decode(charset:java.nio.charset.Charset,start:Int)=runCatching{
            charset.newDecoder().onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
                .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT)
                .decode(java.nio.ByteBuffer.wrap(bytes,start,bytes.size-start)).toString()
        }.getOrNull()
        fun at(i:Int,n:Int)=i<bytes.size&&bytes[i].toInt() and 255==n
        val utf8=Charsets.UTF_8
        val raw=when{
            at(0,0xef)&&at(1,0xbb)&&at(2,0xbf)->decode(utf8,3)
            at(0,0xff)&&at(1,0xfe)->decode(Charsets.UTF_16LE,2)
            at(0,0xfe)&&at(1,0xff)->decode(Charsets.UTF_16BE,2)
            else->decode(utf8,0)?:decode(java.nio.charset.Charset.forName("windows-1251"),0)
        }?:return null
        val text=raw.removePrefix("\uFEFF").replace("\r\n","\n").replace('\r','\n').trim()
        if(text.length !in 1..150000||text.count{it=='\n'}>=1000||
            text.any{it=='\uFFFD'||it.isISOControl()&&it!='\n'&&it!='\t'}||text.none{it.isLetter()})return null
        // Text import accepts TXT/LRC, not HTML pages or binary documents.
        if(text.startsWith("%PDF-")||text.startsWith("PK\u0003\u0004")||
            text.startsWith("<!DOCTYPE",true)||text.startsWith("<html",true))return null
        return text
    }
    private fun time(m:MatchResult):Long? {
        val frac=m.groupValues[3].padEnd(3,'0').toLongOrNull()?:return null
        return (m.groupValues[1].toLong()*60_000L+m.groupValues[2].toLong()*1000L+frac).takeIf{it in 0..MAX_MS}
    }
    /** Locale-independent timestamp formatting without a Formatter per word. */
    fun stamp(ms:Long):String{
        if(ms<0)return String.format(Locale.ROOT,"%02d:%02d.%03d",ms/60_000,ms/1000%60,ms%1000)
        val minutes=ms/60_000
        val seconds=(ms/1000%60).toInt()
        val fraction=(ms%1000).toInt()
        return buildString(12){
            if(minutes<10)append('0');append(minutes);append(':')
            append(('0'.code+seconds/10).toChar());append(('0'.code+seconds%10).toChar());append('.')
            append(('0'.code+fraction/100).toChar());append(('0'.code+fraction/10%10).toChar());append(('0'.code+fraction%10).toChar())
        }
    }
    /** Shift both line and explicit word tags; preserve metadata, text and untimed lines. */
    fun shift(raw:String,delta:Long):String? {
        if(raw.length>200_000||delta !in -120_000L..120_000L)return null
        var found=false
        var invalid=false
        fun tag(m:MatchResult,left:String,right:String):String{
            val old=time(m)
            if(old==null||old+delta>MAX_MS){invalid=true;return m.value}
            return left+stamp((old+delta).coerceAtLeast(0))+right
        }
        val result=raw.split('\n').joinToString("\n"){line->
            val first=lineTag.find(line)
            if(first==null||line.substring(0,first.range.first).isNotBlank())line else {
                found=true
                val prefix=StringBuilder();var end=first.range.first
                prefix.append(line.substring(0,end))
                while(true){
                    val match=lineTag.find(line,end)?:break
                    if(match.range.first!=end)break
                    prefix.append(tag(match,"[","]"));end=match.range.last+1
                }
                prefix.append(wordTag.replace(line.substring(end)){tag(it,"<",">")}).toString()
            }
        }
        return result.takeIf{found&&!invalid}
    }
    private fun render(text:String,words:List<MatchResult>,times:List<Long>):String{
        require(words.size==times.size&&words.isNotEmpty())
        val out=StringBuilder().append('[').append(stamp(times.first())).append(']')
        var cursor=0
        for(i in words.indices){val w=words[i];out.append(text.substring(cursor,w.range.first));out.append('<').append(stamp(times[i])).append('>');out.append(w.value);cursor=w.range.last+1}
        return out.append(text.substring(cursor)).toString()
    }
    class Session(lines:List<String>,private val duration:Long,private val byLine:Boolean=false){
        private data class Line(val text:String,val words:List<MatchResult>)
        private val rows=buildRows(lines)
        private fun buildRows(lines:List<String>):List<Line>{
            require(duration in 1..MAX_MS)
            val result=ArrayList<Line>();var chars=0;var wordCount=0
            for(text in lines){
                if(text.isBlank())continue
                require(result.size<1000&&text.length<=150_000-chars)
                chars+=text.length
                val words=ArrayList<MatchResult>()
                for(word in tokens.findAll(text)){
                    if(key(word.value).isEmpty())continue
                    if(!byLine)require(wordCount<8000)
                    words.add(word);wordCount++
                    if(byLine)break
                }
                result.add(Line(text,words))
            }
            return result
        }
        private val flat=rows.flatMapIndexed{i,line->if(byLine){if(line.words.isEmpty())emptyList()else listOf(i to line.text)}else line.words.map{i to it.value}}
        private val marks=ArrayList<Long>()
        init{require(rows.isNotEmpty()&&flat.isNotEmpty())}
        val total:Int get()=flat.size
        val count:Int get()=marks.size
        val nextWord:String? get()=flat.getOrNull(count)?.second
        val currentLine:String? get()=flat.getOrNull(count)?.let{rows[it.first].text}
        val last:Long? get()=marks.lastOrNull()
        fun mark(ms:Long):Boolean{if(count>=total||ms !in 0..duration||(last?.let{ms<=it}==true))return false;marks.add(ms);return true}
        fun undo():Long?=if(marks.isEmpty())null else marks.removeAt(marks.lastIndex)
        fun build():String?{
            if(count!=total)return null
            var index=0
            return rows.joinToString("\n"){line->if(line.words.isEmpty())line.text else if(byLine)"["+stamp(marks[index++])+"]"+line.text else render(line.text,line.words,marks.subList(index,index+line.words.size)).also{index+=line.words.size}}
        }
    }
    data class MeasuredWord(val ms:Long,val text:String)
    data class Enriched(val raw:String,val lines:Int,val words:Int)
    private fun key(text:String)=punctuation.replace(Normalizer.normalize(text,Normalizer.Form.NFKC).lowercase(Locale.ROOT).replace('ё','е'),"")
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException()}
    private data class Cue(val index:Int,val ms:Long,val text:String,val prefix:String)
    private fun refinementCues(reference:String,source:List<String>):List<Cue>?{
        cancelled()
        if(reference.length>200_000||offsetTag.findAll(reference).any{it.groupValues[1].toLongOrNull()!=0L})return null
        val cues=ArrayList<Cue>()
        for(i in source.indices){cancelled();val line=source[i];val tag=lineTag.find(line)?:continue
            val prefix=line.substring(0,tag.range.first)
            if(prefix.isNotBlank())continue
            val rest=line.substring(tag.range.last+1)
            if(lineTag.find(rest)?.let{rest.substring(0,it.range.first).isBlank()}==true)return null
            val ms=time(tag)?:return null
            if(cues.lastOrNull()?.let{it.ms>=ms}==true)return null
            cues.add(Cue(i,ms,rest,prefix))
        }
        cancelled()
        return cues.takeIf{it.size in 1..1000}
    }
    data class RefinementWindow(val start:Long,val end:Long,val words:List<String>)
    /** Plan only rows that can actually be enriched, before opening a heavy model. */
    fun refinementWindows(reference:String,duration:Long):List<RefinementWindow>{
        cancelled()
        if(reference.length>200_000||duration !in 1..900_000L)return emptyList()
        val cues=refinementCues(reference,reference.split('\n'))?:return emptyList()
        if(cues.size !in 2..250)return emptyList()
        val windows=cues.mapIndexedNotNull{i,cue->
            cancelled()
            if(wordTag.containsMatchIn(cue.text))return@mapIndexedNotNull null
            val words=tokens.findAll(cue.text).map{it.value}.filter{key(it).isNotEmpty()}.toList()
            if(words.size !in 3..35)return@mapIndexedNotNull null
            val end=minOf(cues.getOrNull(i+1)?.ms?:duration,duration,cue.ms+20_000)
            if(end-cue.ms !in 300..20_000L)return@mapIndexedNotNull null
            RefinementWindow(cue.ms,end,words)
        }
        cancelled()
        return windows
    }
    /** Exact, unique complete word sequences inside existing LRC line windows only.
     * Unmatched lines and already timed lines remain byte-for-byte unchanged. */
    fun enrich(reference:String,measured:List<MeasuredWord>):Enriched?{
        cancelled()
        if(reference.length>200_000||measured.size !in 1..20_000)return null
        val source=reference.split('\n').toMutableList()
        val cues=refinementCues(reference,source)?:return null
        val sorted=measured.filter{cancelled();it.ms in 0..MAX_MS}.sortedBy{it.ms}
        cancelled()
        val keys=sorted.map{cancelled();key(it.text)}
        var changed=0;var wordsChanged=0;var cursor=0
        for((i,cue) in cues.withIndex()){
            cancelled()
            val end=cues.getOrNull(i+1)?.ms?:minOf(MAX_MS+1,cue.ms+30_000)
            while(cursor<sorted.size&&sorted[cursor].ms<cue.ms)cursor++
            if(wordTag.containsMatchIn(cue.text))continue
            val words=tokens.findAll(cue.text).filter{key(it.value).isNotEmpty()}.toList();if(words.isEmpty()||words.size>200)continue
            val wanted=words.map{key(it.value)};if(wanted.any{it.isEmpty()})continue
            var chosen=-1;var ambiguous=false;var j=cursor
            while(j+words.size<=sorted.size&&sorted[j].ms<end&&sorted[j].ms<=cue.ms+1500){
                if(j%128==0)cancelled()
                val last=j+words.lastIndex
                if(sorted[last].ms<end&&(0 until words.size).all{k->keys[j+k]==wanted[k]&&(k==0||sorted[j+k].ms>sorted[j+k-1].ms)}){
                    if(chosen>=0){ambiguous=true;break};chosen=j
                };j++
            }
            if(chosen>=0&&!ambiguous){
                val times=sorted.subList(chosen,chosen+words.size).map{it.ms}
                // Keep the original line onset, including deliberate lead-in before first word.
                val generated=render(cue.text,words,times)
                source[cue.index]=cue.prefix+"["+stamp(cue.ms)+"]"+generated.substringAfter(']')
                changed++;wordsChanged+=words.size
            }
        }
        cancelled()
        val result=if(changed==0)null else Enriched(source.joinToString("\n"),changed,wordsChanged)
        cancelled()
        return result
    }
}
