package app.remix.player

/** Conservative reader for LRCLIB Lyricsfile 1.0 block-style scalar documents.
 * Not a general YAML loader: unknown syntax returns the unchanged legacy LRC.
 * Only add explicit word starts to independently matching legacy lines. */
internal object CatalogueWordLyrics {
    private const val MAX=200_000
    private val key=Regex("([a-z_]+):(?: (.*))?")
    private val timestamp=Regex("\\[\\d{1,3}:[0-5]\\d(?:[.:]\\d{1,3})?]")
    private val wordTag=Regex("<\\d{1,3}:\\d{2}(?:[.:]\\d{1,3})?>")
    private class Invalid:RuntimeException()
    private fun bad():Nothing=throw Invalid()
    private fun ensure(ok:Boolean){if(!ok)bad()}
    private data class Field(val key:String,val value:String)
    private data class Entry(val fields:Map<String,String>,val words:List<Map<String,String>>)
    private data class Row(val indent:Int,val value:String)
    private data class Doc(val meta:Map<String,String>,val lines:List<Entry>)
    private fun field(s:String):Field{
        val m=key.matchEntire(s)?:bad();return Field(m.groupValues[1],m.groupValues[2])
    }
    private fun scalar(s:String):String{
        // Single-line strings only. Reject YAML features we do not implement.
        if(s.isEmpty())bad()
        if(s.first()=='\''){
            ensure(s.length>=2&&s.last()=='\'')
            val b=StringBuilder();var i=1
            while(i<s.lastIndex){val c=s[i++];if(c=='\''){ensure(i<s.lastIndex&&s[i]=='\'');i++};b.append(c)}
            return b.toString()
        }
        if(s.first()=='"'){
            ensure(s.length>=2&&s.last()=='"')
            val b=StringBuilder();var i=1
            while(i<s.lastIndex){val c=s[i++];when(c){
                '"'->bad()
                '\\'->{ensure(i<s.lastIndex);when(val e=s[i++]){'"','\\','/'->b.append(e);'t'->b.append('\t');else->bad()}}
                else->b.append(c)
            }}
            return b.toString()
        }
        ensure(s.first() !in "&*!|>{}[]%@`#?:,-\"'"&&!s.contains(": ")&&!s.contains(" #")&&!s.endsWith(':'))
        return s.trimEnd()
    }
    private fun ms(s:String?):Long?=s?.let{ensure(it.matches(Regex("0|[1-9]\\d{0,7}")));it.toLong().also{n->ensure(n in 0..Lrc.MAX_MS)}}
    private class Reader(private val rows:List<Row>){
        private var at=0
        private fun peek()=rows.getOrNull(at)
        private fun take()=rows.getOrNull(at++)?:bad()
        private fun add(map:MutableMap<String,String>,f:Field){ensure(map.put(f.key,f.value)==null)}
        private fun fields(indent:Int):Map<String,String>{
            val map=linkedMapOf<String,String>()
            while(peek()?.indent==indent&&!peek()!!.value.startsWith("- ")){add(map,field(take().value))}
            return map
        }
        private fun sequence(parent:Int,allowWords:Boolean):List<Entry>{
            val result=ArrayList<Entry>();val indent=peek()?.indent?:bad()
            ensure(indent==parent||indent==parent+2)
            while(peek()?.let{it.indent==indent&&it.value.startsWith("- ")}==true){
                if(Thread.currentThread().isInterrupted)throw InterruptedException()
                val map=linkedMapOf<String,String>();var words:List<Map<String,String>>?=null
                val first=field(take().value.substring(2));ensure(first.key!="words");add(map,first)
                while(peek()?.indent==indent+2&&!peek()!!.value.startsWith("- ")){
                    val f=field(take().value)
                    if(f.key=="words"){
                        ensure(allowWords&&words==null)
                        words=if(f.value=="[]")emptyList()else{ensure(f.value.isEmpty());sequence(indent+2,false).map{it.fields}}
                    }else add(map,f)
                }
                ensure(result.size<1000);result.add(Entry(map,words.orEmpty()))
            }
            ensure(result.isNotEmpty());return result
        }
        fun read():Doc{
            val seen=hashSetOf<String>();var version:String?=null;var meta:Map<String,String>?=null;var lines:List<Entry>?=null
            while(peek()!=null){
                val row=take();ensure(row.indent==0);val f=field(row.value);ensure(seen.add(f.key))
                when(f.key){
                    "version"->version=scalar(f.value)
                    "metadata"->{ensure(f.value.isEmpty());meta=fields(2);ensure(meta.isNotEmpty())}
                    "lines"->{ensure(f.value.isEmpty());lines=sequence(0,true)}
                    // The separate plain representation may contain annotations; never replace it.
                    "plain"->{if(f.value in setOf("|","|-","|+",">",">-",">+")){while(peek()?.indent?.let{it>0}==true)take()}else scalar(f.value)}
                    else->bad()
                }
            }
            ensure(version=="1.0");return Doc(meta?:bad(),lines?:bad())
        }
    }
    fun enhance(legacy:String?,yaml:String?,title:String,artist:String,seconds:Long):String?{
        if(legacy.isNullOrBlank()||yaml.isNullOrBlank()||legacy.length>MAX||yaml.length>MAX||seconds !in 1..86400||wordTag.containsMatchIn(legacy)||legacy.contains("[offset:",true))return legacy
        return try{convert(legacy,yaml,title,artist,seconds)}catch(_:Invalid){legacy}
    }
    private fun convert(legacy:String,yaml:String,title:String,artist:String,seconds:Long):String{
        ensure(yaml.none{it.isISOControl()&&it !in "\r\n\t"})
        val rows=yaml.lineSequence().filter{it.isNotBlank()}.map{s->
            val indent=s.takeWhile{it==' '}.length;ensure(indent<=12&&!s.drop(indent).startsWith('\t'))
            Row(indent,s.drop(indent))
        }.take(12_001).toList();ensure(rows.size<=12_000)
        val doc=Reader(rows).read();val meta=doc.meta
        ensure(scalar(meta["title"]?:bad()).trim()==title.trim()&&scalar(meta["artist"]?:bad()).trim()==artist.trim())
        ensure(meta["offset_ms"]==null||meta["offset_ms"]=="0");ensure(meta["instrumental"]==null||meta["instrumental"]=="false")
        val precise=ms(meta["duration_ms"]);if(precise!=null)ensure(kotlin.math.abs(precise-seconds*1000)<=1000)
        val limit=minOf(Lrc.MAX_MS,precise?:seconds*1000+999)
        val cues=Lrc.parse(legacy);ensure(cues.isNotEmpty()&&cues.size==doc.lines.size&&cues.map{it.ms}.distinct().size==cues.size)
        val updates=HashMap<Long,String>();var previousEnd=-1L;var lastStart=-1L
        fun text(s:String?):String=scalar(s?:bad()).also{ensure(it.isNotBlank()&&it.none{c->c.isISOControl()}&&!timestamp.containsMatchIn(it)&&!wordTag.containsMatchIn(it)&&!it.contains("[offset:",true))}
        for((i,entry) in doc.lines.withIndex()){
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            val f=entry.fields;ensure(f.keys.all{it in setOf("text","start_ms","end_ms")})
            val start=ms(f["start_ms"])?:bad();val end=ms(f["end_ms"])
            val line=text(f["text"]);val cue=cues[i]
            ensure(start>lastStart&&start>=previousEnd&&start<=limit&&cue.ms==start&&cue.text==line.trim())
            if(end!=null)ensure(end in start..limit)
            val next=if(i<cues.lastIndex)cues[i+1].ms else limit+1
            ensure(end==null||end<=next)
            if(entry.words.isNotEmpty()){
                val out=StringBuilder();val plain=StringBuilder();var prev=-1L;var wordEnd=start
                for(w in entry.words){
                    ensure(w.keys.all{it in setOf("text","start_ms","end_ms")})
                    val word=text(w["text"]);val at=ms(w["start_ms"])?:bad();val stop=ms(w["end_ms"])
                    ensure(at>=start&&at>prev&&at>=wordEnd&&at<=limit&&at<next&&(end==null||at<end))
                    if(stop!=null)ensure(stop>=at&&stop<=next&&stop<=limit&&(end==null||stop<=end))
                    out.append('<').append(LyricSync.stamp(at)).append('>').append(word);plain.append(word);prev=at;wordEnd=stop?:at
                }
                ensure(plain.toString()==line)
                updates[start]=out.toString()
            }
            previousEnd=end?:start;lastStart=start
        }
        if(updates.isEmpty())return legacy
        val result=legacy.split('\n').joinToString("\n"){line->
            val parsed=Lrc.parseLine(line,0).toList()
            val replacement=parsed.singleOrNull()?.let{updates[it.ms]}
            if(replacement!=null){val tag=timestamp.findAll(line).toList();ensure(tag.size==1&&line.substring(0,tag[0].range.first).isBlank());line.substring(0,tag[0].range.last+1)+replacement}else line
        }
        ensure(result.length<=MAX)
        val after=Lrc.parse(result);ensure(after.size==cues.size)
        for(i in cues.indices){val w=WordLyrics.parse(after[i]);ensure(after[i].ms==cues[i].ms&&w.text==cues[i].text);if(updates.containsKey(after[i].ms))ensure(w.words.size==doc.lines[i].words.size)}
        return result
    }
}
