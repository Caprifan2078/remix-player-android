package app.remix.player
import java.text.Normalizer
import java.util.Locale
/** Search all metadata, keeping version terms in one recording plus its original. */
class LibrarySearch<T>(items:List<T>, private val id:(T)->String, group:(T)->String, private val fields:(T)->List<String>){
    private data class Row<T>(val item:T,val text:String,val folded:String=LyricsMatch.searchKey(text))
    private val roots=items.filter{ id(it)==group(it) }.associateBy(id)
    // Snapshot relationships immediately; expensive text normalization is deferred
    // until the first nonempty search. Empty libraries and browsing never need it.
    private val versionItems=items.filter{group(it) in roots&&id(it)!=group(it)}.groupBy(group)
    private val rootText by lazy { roots.mapValues{(_,item)->checkCancelled();searchText(fields(item).joinToString(" "))} }
    private val rootFold by lazy { rootText.mapValues{(_,text)->checkCancelled();LyricsMatch.searchKey(text)} }
    // Only index versions of roots that did not match. Access is confined to
    // synchronized find; interrupted construction cannot publish a partial group.
    private val versionRows=HashMap<String,List<Row<T>>>()
    private fun rowsFor(key:String):List<Row<T>> {
        val versions=versionItems[key]?:return emptyList()
        return versionRows.getOrPut(key){
            val prefix=rootText.getValue(key)+" "
            versions.map{checkCancelled();Row(it,prefix+searchText(fields(it).joinToString(" ")))}
        }
    }
    private val allVersions=versionItems
    data class Match<T>(val original:T,val originalMatches:Boolean,val versions:List<T>)
    private var previousTerms:List<String>?=null
    private var previousFolded:List<String> = emptyList()
    private var lastQuery:String?=null
    private var lastResult:Map<String,Match<T>> = emptyMap()
    private var previousResult:Map<String,Match<T>> = emptyMap()
    private fun checkCancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException()}
    private val browsing by lazy { roots.mapValues{(_,root)->Match(root,true,emptyList())} }
    /** Empty browsing never takes the inference/index lock. */
    fun browse():Map<String,Match<T>> = browsing
    @Synchronized fun find(query:String):Map<String,Match<T>>{
        checkCancelled()
        if(query==lastQuery)return lastResult
        val requested=terms(query)
        var result=findTerms(requested)
        if(result.isEmpty()){
            val seen=hashSetOf(requested)
            for(alternative in LyricsMatch.layoutVariants(query)){
                val next=terms(alternative)
                if(next.isEmpty()||!seen.add(next))continue
                result=findTerms(next)
                if(result.isNotEmpty())break
            }
        }
        lastQuery=query;lastResult=result;return result
    }
    private fun terms(query:String)=versionTerms(normalize(query)).split(' ').filter{it.isNotEmpty()}.distinct()
    private fun findTerms(terms:List<String>):Map<String,Match<T>>{
        val old=previousTerms
        if(old==terms)return previousResult
        if(terms.isEmpty()){
            previousTerms=terms;previousFolded=emptyList();previousResult=browse();return previousResult
        }
        val folded=terms.map(LyricsMatch::searchKey)
        fun matches(text:String,canonical:String)=terms.indices.all{i->text.contains(terms[i])||(folded[i].isNotBlank()&&canonical.contains(folded[i]))}
        // Both the literal and transliterated branches must imply the previous term.
        // A nonempty folded token cannot imply a previous token with an empty fold (ь/ъ).
        val narrowing=old!=null&&old.isNotEmpty()&&old.indices.all{i->
            terms.indices.any{j->terms[j].contains(old[i])&&(folded[j].isBlank()||
                (previousFolded[i].isNotBlank()&&folded[j].contains(previousFolded[i])))}
        }
        val keys=if(narrowing)previousResult.keys else roots.keys
        val out=linkedMapOf<String,Match<T>>()
        for(key in keys){
            checkCancelled()
            val root=roots.getValue(key)
            val originalMatches=matches(rootText.getValue(key),rootFold.getValue(key))
            val versions=if(originalMatches)allVersions[key].orEmpty()else{
                var matched:MutableList<T>?=null
                for(row in rowsFor(key)){
                    checkCancelled()
                    if(matches(row.text,row.folded)){if(matched==null)matched=ArrayList();matched.add(row.item)}
                }
                matched?:emptyList()
            }
            if(originalMatches||versions.isNotEmpty())out[key]=Match(root,originalMatches,versions)
        }
        checkCancelled();previousTerms=terms;previousFolded=folded;previousResult=out;return out
    }
    companion object{
        private val marks=Regex("\\p{M}+")
        private val separators=Regex("[^\\p{L}\\p{N}]+")
        // Discovery aliases only: do not modify recording IDs, group identity,
        // saved lyrics, version selection or the strict automatic lyric matcher.
        private val versionAliases=listOf(
            Regex("""(?<![\p{L}\p{N}])(?:sped ?up|speed ?up|спидап|ускоренн(?:ы[ий]|ая|ое|ые))(?![\p{L}\p{N}])""") to "speedup",
            Regex("""(?<![\p{L}\p{N}])(?:slowed(?: down)?|замедленн(?:ы[ий]|ая|ое|ые))(?![\p{L}\p{N}])""") to "slowed",
            Regex("""(?<![\p{L}\p{N}])(?:nightcore|на[ий]ткор)(?![\p{L}\p{N}])""") to "nightcore",
            Regex("""(?<![\p{L}\p{N}])(?:hardstyle|хардста[ий]л)(?![\p{L}\p{N}])""") to "hardstyle",
            Regex("""(?<![\p{L}\p{N}])(?:phonk|фонк)(?![\p{L}\p{N}])""") to "phonk",
            Regex("""(?<![\p{L}\p{N}])(?:remix|ремикс)(?![\p{L}\p{N}])""") to "remix"
        )
        private fun versionTerms(normalized:String):String=versionAliases.fold(normalized){text,(pattern,value)->pattern.replace(text,value)}
        private fun searchText(s:String):String{
            val raw=normalize(s);val canonical=versionTerms(raw)
            return if(raw==canonical)raw else "$raw $canonical"
        }
        fun normalize(s:String):String=Normalizer.normalize(s.lowercase(Locale.ROOT),Normalizer.Form.NFKD).replace(marks,"").replace(separators," ").trim()
    }
}
