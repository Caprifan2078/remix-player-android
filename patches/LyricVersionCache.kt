package app.remix.player

/** Cache effective lyrics and their revision together. Source edits and ratio changes
 * invalidate by exact value; unknown ratios never inherit fabricated timestamps. */
internal class LyricVersionCache(private val capacity:Int=4){
    init{require(capacity in 1..16)}
    private data class Input(val group:String,val ratio:Double?,val own:String,val original:String)
    data class Document(val raw:String,val revision:String)
    private data class Entry(val input:Input,val document:Document)
    private val cache=LinkedHashMap<String,Entry>(capacity,0.75f,true)
    @Synchronized fun resolve(uri:String,group:String,ratio:Double?,own:String,original:String):Document{
        val input=Input(group,ratio,own,original)
        cache[uri]?.takeIf{it.input==input}?.let{return it.document}
        val canInherit=uri!=group&&ratio!=null&&ratio.isFinite()&&ratio in .4..1.8
        val raw=when{
            own.isNotBlank()&&canInherit&&own.length<=LyricDocument.MAX_CHARS&&original.length<=LyricDocument.MAX_CHARS&&
                Lrc.parse(own).isEmpty()&&Lrc.parse(original).isNotEmpty()&&sameWords(own,LyricDocument.plain(original))->TimeStretch.lyrics(original,ratio!!)
            own.isNotBlank()->own
            canInherit->TimeStretch.lyrics(original,ratio!!)
            else->""
        }
        val doc=Document(raw,LyricDocument.revision(group,ratio,raw))
        if(own.length<=LyricDocument.MAX_CHARS&&original.length<=LyricDocument.MAX_CHARS){
            cache[uri]=Entry(input,doc)
            while(cache.size>capacity)cache.remove(cache.keys.first())
        }else cache.remove(uri)
        return doc
    }
    companion object{
        private fun sameWords(a:String,b:String)=a.replace("\r\n","\n").replace('\r','\n').trim()==b.replace("\r\n","\n").replace('\r','\n').trim()
        /** Plain writes must not silently erase usable line or word markers.
         * Matching words retain the exact document; differing words require
         * explicit editing of the LRC or a genuinely aligned replacement. */
        fun preserveTiming(before:String,proposed:String):String?{
            if(Lrc.parse(before).isEmpty()||Lrc.parse(proposed).isNotEmpty())return proposed
            return if(sameWords(LyricDocument.plain(before),proposed))before else null
        }
    }
    /** For a manually linked version only: explicitly offer original words without timing. */
    fun originalWords(uri:String,group:String,own:String,original:String):String? =
        if(uri==group||own.isNotBlank()||original.isBlank()||original.length>150000)null
        else LyricDocument.plain(original).takeIf{it.isNotBlank()&&it.length<=150000}
}
