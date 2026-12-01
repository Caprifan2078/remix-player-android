package app.remix.player

import java.text.Normalizer
import java.util.Locale
import kotlin.math.abs

/** Rank and cross-check metadata without merging recordings or inferring download rights. */
internal object DiscoveryRank {
    data class Entry(
        val source:String,val id:String,val title:String,val artist:String,val ms:Long=0,
        val date:String="",val edition:String="",val album:String="",val isrcs:Set<String> = emptySet(),
        val downloadable:Boolean=false
    )
    private val punctuation=Regex("[^\\p{L}\\p{N}]+")
    private val years=Regex("\\b(?:19|20)\\d{2}\\b")
    private val variants=Regex("(?i)\\b(?:demo|live|remix|mix|remaster(?:ed)?|radio|extended|club|instrumental|acoustic|sped[ -]?up|slowed|nightcore|rework|edit|version|demo)\\b|демо|ремикс|концерт|ускор|замедл")
    fun normalize(s:String)=punctuation.replace(Normalizer.normalize(s,Normalizer.Form.NFKC).lowercase(Locale.ROOT).replace('ё','е')," ").trim()
    private fun words(s:String)=normalize(s).split(' ').filter{it.isNotBlank()}.toSet()
    private fun versionWords(s:String)=variants.findAll(normalize(s)).map{normalize(it.value)}.toSet()
    fun score(query:String,r:Entry):Int{
        val wanted=words(query)
        if(wanted.isEmpty())return 0
        val title=words(r.title);val artist=words(r.artist);val edition=words(r.edition);val album=words(r.album)
        val combined=title+artist+edition+album+words(r.date)
        val version=versionWords(query)
        val gotVersion=versionWords(r.title+" "+r.edition+" "+r.album)
        val requestedYears=years.findAll(query).map{it.value}.toSet()
        val actualYears=years.findAll(r.title+" "+r.edition+" "+r.date+" "+r.album).map{it.value}.toSet()
        val matched=wanted.count{it in combined}
        var score=matched*20-(wanted.size-matched)*30
        score+=wanted.count{it in title}*5+wanted.count{it in artist}*5
        if(normalize(query)==normalize(r.title+" "+r.artist)||normalize(query)==normalize(r.artist+" "+r.title))score+=50
        if(version.isNotEmpty())score+=if(gotVersion.containsAll(version))45 else -50
        if(requestedYears.isNotEmpty())score+=if(actualYears.intersect(requestedYears).isNotEmpty())35 else -25
        return score
    }
    fun rank(query:String,rows:List<Entry>):List<Entry> = rows.distinctBy{it.source to it.id}
        .map{it to score(query,it)}
        .sortedWith(compareByDescending<Pair<Entry,Int>>{it.second}).map{it.first}
    /** A shared ISRC is evidence of a shared recording. Similar title/duration alone
     * only indicates comparable metadata, never identical audio. */
    enum class Evidence{NONE,SIMILAR_METADATA,SHARED_ISRC}
    fun evidence(a:Entry,b:Entry):Evidence{
        if(a.source==b.source)return Evidence.NONE
        if(normalize(a.artist)!=normalize(b.artist)||normalize(a.title)!=normalize(b.title))return Evidence.NONE
        if(a.ms<=0||b.ms<=0||abs(a.ms-b.ms)>1500)return Evidence.NONE
        if(versionWords(a.title+" "+a.edition)!=versionWords(b.title+" "+b.edition))return Evidence.NONE
        if(a.isrcs.isNotEmpty()&&b.isrcs.isNotEmpty())return if(a.isrcs.intersect(b.isrcs).isNotEmpty())Evidence.SHARED_ISRC else Evidence.NONE
        val ay=years.find(a.date)?.value;val by=years.find(b.date)?.value
        if(ay!=null&&by!=null&&ay!=by)return Evidence.NONE
        return Evidence.SIMILAR_METADATA
    }
    fun label(r:Entry):String=listOf(r.edition,r.album,r.date.take(10)).filter{it.isNotBlank()}.distinct().joinToString(" · ")
}
