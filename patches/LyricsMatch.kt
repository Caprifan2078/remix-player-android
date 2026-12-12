package app.remix.player

import java.util.Locale

/** Normalize common filename artifacts without guessing that a remix is an original. */
internal object LyricsMatch {
    private val rx0=Regex("(?i)\\.(mp3|flac|wav|m4a|ogg|opus)$")
    private val rx1=Regex("(?i)[\\[(]?(?:www[._])?[a-z0-9_-]+\\.(?:com|ru|net|org)[\\])]?")
    private val rx2=Regex("(?i)[\\[(]?www_[a-z0-9_-]+_(?:ru|com|net)[\\])]?")
    private val rx3=Regex("\\s+")
    private val rx4=Regex("^\\d{1,3}[ ._-]+(?=\\p{L})")
    private val rx5=Regex("(?iu)^(?:\\d{2})?(?:t\\.?a\\.?t\\.?u\\.?|тату)\\s+(.+)$")
    private val rx6=Regex("\\s+[-–—]\\s+")
    private val rx7=Regex("(?iu)^(две\\s+тысячи\\s+ярдов|пошлая\\s+молли)\\s+(.+)$")
    private val rx8=Regex("[^\\p{L}\\p{N}]+")
    private val rx9=Regex("(?i)\\s+(?:hardstyle\\s+remix|phonk\\s+remix|sped[ -]?up|speed[ -]?up|slowed(?:\\s*\\+\\s*reverb)?|nightcore|remix|hardstyle)\\s*$")
    private val rx10=Regex("(?i)\\s*[【\\[(]\\s*(?:rus|ru|russian|рус|русский|eng|en|english|cover|кавер)\\s*[】\\])]\\s*$")
    private val rx11=Regex("^\\s*[【\\[][^】\\]]{1,32}[】\\]]\\s*")
    private val rx12=Regex("[\\p{L}\\p{N}]+")
    private val dottedTatu=Regex("(?i)t\\.a\\.t\\.u\\.")
    private val embeddedExtension=Regex("(?i)\\.(?:mp3|flac|wav|m4a|ogg|opus)(?=\\s|$)")
    private val loosePunctuation=Regex("[~〜～,，.。!?！？]+")
    data class Query(val title:String,val artist:String)
    private fun clean(s:String)=s.trim()
        .replace(rx0,"")
        .replace(rx1," ")
        .replace(rx2," ")
        .replace('_',' ').replace(rx3," ").trim(' ','-','_')
    fun query(title:String,artist:String):Query{
        var t=clean(title)
        var a=clean(artist).takeUnless{it.lowercase(Locale.ROOT) in setOf("неизвестный исполнитель","unknown artist","unknown","<unknown>","неизвестно")} .orEmpty()
        // Track numbers separated from names are filename metadata, not song identity.
        t=t.replace(rx4,"").trim()
        // The observed filename has a two-digit track index glued to t.A.T.u.
        // Recognize this specific unambiguous artist alias, not arbitrary glued words.
        val tatu=rx5.matchEntire(t)
        if(a.isBlank()&&tatu!=null&&!t.contains(rx6)){a="t.A.T.u.";t=tatu.groupValues[1]}
        // Common downloader filenames omit the artist/title delimiter.
        // Match a complete known artist prefix, not an arbitrary first word.
        val knownPrefix=rx7.matchEntire(t)
        if(a.isBlank()&&knownPrefix!=null&&!t.contains(rx6)){a=knownPrefix.groupValues[1];t=knownPrefix.groupValues[2]}
        // A metadata title may legitimately start with the artist's name.
        // Only remove a glued prefix when the original filename explicitly uses an underscore separator.
        val encodedArtist=clean(artist).replace(' ','_')
        if(a.isNotBlank()&&encodedArtist.isNotBlank()&&title.trim().startsWith(encodedArtist+"_",ignoreCase=true)&&t.startsWith(a+" ",ignoreCase=true)&&!t.contains(rx6))t=t.substring(a.length).trim()
        // A known artist can prefix a filename without spaces around the dash.
        // Do not guess the artist from an ambiguous undelimited title.
        if(a.isNotBlank()&&t.startsWith(a,ignoreCase=true)){
            val rest=t.substring(a.length)
            if(rest.isNotEmpty()&&rest[0] in "-–—"){
                val candidate=rest.substring(1).trim()
                if(candidate.isNotBlank())t=candidate
            }
        }
        val parts=t.split(rx6,limit=2)
        if(parts.size==2&&parts.all{it.isNotBlank()}){
            if(a.isBlank()){a=parts[0];t=parts[1]}
            else if(key(a)==key(parts[0]))t=parts[1]
        }
        return Query(t,a)
    }
    fun key(s:String)=clean(s).lowercase(Locale.ROOT).replace('ё','е').replace(rx8," ").trim()
    private val ru="абвгдежзийклмнопрстуфхцчшщъыьэюя"
    private val latin=listOf("a","b","v","g","d","e","zh","z","i","y","k","l","m","n","o","p","r","s","t","u","f","kh","ts","ch","sh","shch","","y","","e","yu","ya")
    private val transliterationPairs=latin.zip(ru.toList()).filter{it.first.isNotEmpty()}.distinctBy{it.first}.sortedByDescending{it.first.length}
    private fun roman(s:String)=buildString{for(c in key(s)){val i=ru.indexOf(c);append(if(i<0)c.toString() else latin[i])}}
    private fun cyrillic(s:String):String{
        val text=key(s);if(text.any{it in ru})return text
        val pairs=transliterationPairs
        return buildString{var i=0;while(i<text.length){val pair=pairs.firstOrNull{text.startsWith(it.first,i)};if(pair==null){append(text[i]);i++}else{append(pair.second);i+=pair.first.length}}}
    }
    /** Loose key for discovery only, never sufficient to attach timed lyrics. */
    fun searchKey(s:String)=roman(s).replace("shch","sch").replace("kh","h").replace("ia","ya").replace("iu","yu").replace("yo","e").replace("iy","i").replace("ii","i").replace("y","i")
    fun layoutVariants(s:String):List<String>{
        val en="`qwertyuiop[]asdfghjkl;'zxcvbnm,.";val cy="ёйцукенгшщзхъфывапролджэячсмитьбю"
        fun flip(word:String):String{
            val w=word.lowercase(Locale.ROOT);val letters=w.filter{it.isLetter()}
            if(letters.length<2)return word
            val from=when{letters.all{it in en}->en;letters.all{it in cy}->cy;else->return word};val to=if(from==en)cy else en
            return w.map{c->val i=from.indexOf(c);if(i<0)c else to[i]}.joinToString("")
        }
        val words=s.trim().split(rx3);val changed=words.map(::flip)
        return (listOf(changed.joinToString(" "))+words.indices.take(8).map{i->words.mapIndexed{j,w->if(i==j)changed[j]else w}.joinToString(" ")}).filter{it!=s}.distinct()
    }
    /** Artist playlist identity is intentionally separate from lyrics recording identity.
     * Merge full-name casing, punctuation, spacing and transliteration. Never merge
     * unrelated artists merely because a substring matches. */
    fun artistPlaylistKey(s:String):String{
        val k=key(s).replace(" ","")
        if(k.isBlank()||k in setOf("unknown","unknownartist","неизвестныйисполнитель","неизвестно","безисполнителя"))return ""
        if(k in setOf("badcurt","бэдкёрт","бэдкерт","бадкурт","бедкерт","бадкерт"))return "badcurt"
        if(k in setOf("tatu","тату"))return "tatu"
        // The deliberately lossy local-search fold is not an identity key.
        val transliterated=roman(s).replace(" ","")
        return when(transliterated){
            "viktortsoi","viktortsoy","viktortzoy"->"viktortsoy"
            else->transliterated
        }
    }
    fun artistPlaylistLabels(names:List<String>):Map<String,String>{
        val keys=HashMap<String,String>()
        val counts=linkedMapOf<String,MutableMap<String,Int>>()
        for((i,name) in names.withIndex()){
            if(i%256==0&&Thread.currentThread().isInterrupted)throw InterruptedException()
            val key=keys.getOrPut(name){artistPlaylistKey(name)}
            if(key.isBlank())continue
            val aliases=counts.getOrPut(key){HashMap()}
            val label=name.trim()
            aliases[label]=(aliases[label]?:0)+1
        }
        val order=compareByDescending<Map.Entry<String,Int>>{it.value}
            .thenByDescending{it.key.contains(' ')}
            .thenByDescending{it.key.firstOrNull()?.isUpperCase()==true}
            .thenBy{it.key.lowercase(Locale.ROOT)}.thenBy{it.key}
        return counts.mapValues{(_,aliases)->
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            aliases.entries.minWithOrNull(order)!!.key
        }
    }
    private fun artistKey(s:String):String{
        val k=key(s)
        return if(k.replace(" ","") in setOf("tatu","тату"))"tatu" else k
    }
    private fun cross(a:String,b:String)=a.isNotBlank()&&b.isNotBlank()&&((a.any{it in ru}&&b.none{it in ru})||(b.any{it in ru}&&a.none{it in ru}))&&roman(a)==roman(b)
    fun variants(q:Query):List<Query>{
        val alias=if(artistKey(q.artist)=="tatu")if(key(q.artist).any{it in ru})"t.A.T.u." else "Тату" else q.artist
        fun other(s:String)=if(key(s).any{it in ru})roman(s) else cyrillic(s)
        val alternate=Query(other(q.title),if(alias!=q.artist)alias else other(q.artist))
        return listOf(q,Query(q.title,if(alias!=q.artist)alias else other(q.artist)),Query(alternate.title,q.artist),alternate).filter{it.title.isNotBlank()}.distinctBy{key(it.title) to key(it.artist)}.take(4)
    }
    /** Pick the most useful second spelling for manual plain-text lookup.
     * When scripts differ, keep the already-readable field unchanged. */
    fun alternateProviderQuery(q:Query):Query? {
        val options=variants(q).drop(1)
        val titleRu=key(q.title).any{it in ru};val artistRu=key(q.artist).any{it in ru}
        if(titleRu!=artistRu){
            val single=options.firstOrNull{candidate->
                if(titleRu)key(candidate.artist)==key(q.artist)&&key(candidate.title)!=key(q.title)
                else key(candidate.title)==key(q.title)&&key(candidate.artist)!=key(q.artist)
            }
            if(single!=null)return single
        }
        return options.asReversed().firstOrNull{key(it.title)!=key(q.title)||key(it.artist)!=key(q.artist)}
    }
    // Discovery only: never automatically attach a timed original to an unknown edit.
    private val versionTag=Regex("(?i)\\s*(?:[\\[(]\\s*(?:sped[ -]?up|speed[ -]?up|slowed(?:\\s*(?:\\+|&)\\s*reverb)?|nightcore(?:\\s+reverb)?|remix)(?:\\s+version)?\\s*[\\])]|\\s+[·–—-]\\s+(?:sped[ -]?up|speed[ -]?up|slowed(?:\\s*(?:\\+|&)\\s*reverb)?|nightcore(?:\\s+reverb)?|remix)(?:\\s+version)?|\\s+(?:sped[ -]?up|speed[ -]?up|slowed\\s*\\+\\s*reverb|nightcore))\\s*$")
    // Only trailing, explicitly version-marked brackets are removed for discovery.
    // Keep a named remix in the strict recording identity.
    private val namedVersion=Regex("(?iu)\\s*[\\[(][^\\[\\]()]{0,100}(?<![\\p{L}\\p{N}])(?:remix|mix|edit|bootleg|nightcore|slowed|sped[ -]?up|ремикс|микс)(?![\\p{L}\\p{N}])[^\\[\\]()]{0,100}[\\])]\\s*$")
    private val extraVersion=Regex("""(?iu)\s*[\[(]\s*(?:hardstyle|phonk|speed[ -]?up|sped[ -]?up|nightcore|slowed|reverb|remix|version|ремикс|хардстайл)(?:[\s+&/·–—-]+(?:hardstyle|phonk|speed[ -]?up|sped[ -]?up|nightcore|slowed|reverb|remix|version|ремикс|хардстайл))*\s*[\])]\s*$""")
    private val fileSuffix=Regex("""(?iu)\s+(?:\d{2,4}\s*k(?:bps|b/s)|official\s+(?:music\s+)?video|official\s+audio)\s*$""")
    fun originalQuery(q:Query):Query{
        var title=DiscoveryVersionTags.strip(q.title)
        repeat(12){
            val next=DiscoveryVersionTags.strip(title.replace(fileSuffix,"").replace(extraVersion,"").replace(namedVersion,"").replace(versionTag,"").replace(rx9,"")).trim(' ','-','·','–','—')
            if(next.isBlank()||next==title)return Query(title,q.artist)
            title=next
        }
        return Query(title,q.artist)
    }
    /** Manual discovery may correct a keyboard layout, but never changes the
     * strict recording identity used by automatic timed-lyrics attachment. */
    /** Broaden discovery only, retaining the exact recording identity for auto-attachment.
     * Language/covers/uploader tags must not silently become the original song. */
    fun discoveryQuery(q:Query):Query{
        val language=rx10
        val uploader=rx11
        // Decorative separators are useful for discovery but do not change strict identity.
        fun decoration(s:String)=s.replace(Regex("[|•★☆✦♫♪]+")," ").replace(rx3," ").trim()
        val title=decoration(q.title.replace(language,"")).ifBlank{q.title}
        val artist=decoration(DiscoveryVersionTags.strip(q.artist.replace(uploader,"").trim(),allowEmpty=true))
        return Query(title,artist)
    }
    /** A credited remixer can occupy the artist metadata field. Only recover
     * the original artist when the explicit remix credit matches that metadata.
     * This is discovery/ranking only, not recording identity. */
    private val creditedRemix=Regex("""(?iu)\s*[\[(]\s*([^\[\]()]{1,80}?)\s+(?:remix|edit|bootleg|ремикс|микс)\s*[\])]\s*$""")
    fun discoveryOriginal(q:Query):Query{
        val base=originalQuery(q)
        val credit=creditedRemix.find(q.title)?.groupValues?.get(1)?:return base
        if(key(q.artist).isBlank()||key(credit)!=key(q.artist))return base
        val parts=base.title.split(rx6,limit=2)
        if(parts.size!=2||parts.any{it.isBlank()})return base
        return Query(parts[1].trim(),parts[0].trim())
    }
    fun discoveryPaths(q:Query,manual:Boolean=false):List<String>{
        val original=discoveryOriginal(q)
        val variants=(listOf(q,original)+variants(q)+variants(original))
            .distinctBy{key(it.title) to key(it.artist)}
        fun enc(s:String)=java.net.URLEncoder.encode(s.take(200),"UTF-8")
        fun structured(v:Query)="search?track_name="+enc(v.title)+(if(v.artist.isBlank())"" else "&artist_name="+enc(v.artist))
        fun generic(v:Query)="search?q="+enc(listOf(v.artist,v.title).filter{it.isNotBlank()}.joinToString(" "))
        val relaxed=discoveryQuery(original)
        val primary=listOf(structured(relaxed),structured(original),structured(q),generic(relaxed),generic(q),generic(original)).distinct()
        // Additional search spelling only; exact query and recording identity remain intact.
        // Preserve the established dotted t.A.T.u. alias.
        fun punctuation(s:String):String {
            val aliases=dottedTatu.replace(s){it.value.replace('.', '\u0001')}
            val protected=embeddedExtension.replace(aliases){it.value.replace('.', '\u0001')}
            return protected.replace(loosePunctuation," ").replace('\u0001','.').replace(rx3," ").trim()
        }
        val simplified=Query(punctuation(relaxed.title),punctuation(relaxed.artist))
        val punctuationPath=if(simplified.title.isNotBlank()&&simplified!=relaxed)listOf(structured(simplified))else emptyList()
        val alternate=variants.map(::structured).filter{it !in primary}
        val titleOnly=if(original.artist.isNotBlank())listOf(structured(relaxed.copy(artist="")))else emptyList()
        // Reserve one bounded request for the original's bilingual identity, not
        // merely an artist alias attached to the remix filename.
        val bilingualOriginal=variants(original).asReversed().map(::structured).firstOrNull{it !in primary}
        if(!manual)return (primary.take(1)+punctuationPath+primary.drop(1).take(3)+titleOnly+listOfNotNull(bilingualOriginal)+primary.drop(4)+alternate).distinct().take(6)
        val corrected=layoutVariants(original.title).firstOrNull{key(it)!=key(original.title)}
        val correctedArtist=layoutVariants(original.artist).firstOrNull{key(it)!=key(original.artist)}
        val layout=if(corrected.isNullOrBlank())emptyList() else {
            val sameArtist=Query(corrected,original.artist)
            val both=Query(corrected,correctedArtist?:original.artist)
            listOf(structured(sameArtist),generic(both))
        }
        // Keep at least one transliteration/artist-alias fallback when available.
        return (primary.take(1)+punctuationPath+primary.drop(1).take(3)+titleOnly+listOfNotNull(bilingualOriginal)+layout+primary.drop(4)+alternate).distinct().take(6)
    }
    /** Ratio is proposed only after a human identifies the same full song. */
    fun confirmedRatio(originalSeconds:Long,versionMs:Long):Double?{
        if(originalSeconds !in 5..86400||versionMs !in 5000..86400000)return null
        return (originalSeconds*1000.0/versionMs).takeIf{it in .5..2.0}
    }
    data class Candidate(val title:String,val artist:String,val seconds:Long,val synced:Boolean)
    enum class TimingKind { PLAIN, SAME_LENGTH, KNOWN_SPEED, POSSIBLE_SPEED, UNKNOWN }
    data class TimingAdvice(val kind:TimingKind,val ratio:Double?=null)
    /** Duration alone is only a suggestion; never proof that two recordings have the same structure. */
    fun timingAdvice(seconds:Long,targetMs:Long,synced:Boolean,knownRatio:Double?):TimingAdvice{
        if(!synced)return TimingAdvice(TimingKind.PLAIN)
        val estimated=confirmedRatio(seconds,targetMs)?:return TimingAdvice(TimingKind.UNKNOWN)
        val known=knownRatio?.takeIf{it.isFinite()&&it in .5..2.0&&kotlin.math.abs(targetMs*it-seconds*1000.0)<=3000.0}
        if(known!=null&&kotlin.math.abs(known-1.0)>.005)return TimingAdvice(TimingKind.KNOWN_SPEED,known)
        if(kotlin.math.abs(seconds*1000L-targetMs)<=1000L)return TimingAdvice(TimingKind.SAME_LENGTH,1.0)
        return TimingAdvice(TimingKind.POSSIBLE_SPEED,estimated)
    }
    /** Candidate discovery is broader than permission to reuse a timeline.
     * A same-name song by another artist, or unknown metadata, must never
     * imply that changing playback speed will synchronize its lyrics. */
    fun timingIdentity(q:Query,r:Candidate):Boolean{
        val base=discoveryQuery(discoveryOriginal(q))
        val rt=discoveryQuery(originalQuery(Query(r.title,r.artist)))
        val title=key(base.title);val candidateTitle=key(rt.title)
        val artist=artistKey(base.artist);val candidateArtist=artistKey(rt.artist)
        return title.isNotBlank()&&artist.isNotBlank()&&candidateArtist.isNotBlank()&&
            (title==candidateTitle||cross(title,candidateTitle))&&
            (artist==candidateArtist||cross(artist,candidateArtist))
    }
    fun candidateTimingAdvice(q:Query,r:Candidate,targetMs:Long,knownRatio:Double?):TimingAdvice{
        if(!r.synced)return TimingAdvice(TimingKind.PLAIN)
        if(!timingIdentity(q,r))return TimingAdvice(TimingKind.UNKNOWN)
        return timingAdvice(r.seconds,targetMs,true,knownRatio)
    }
    /** Manual result order: identity first, then usable timings and duration. No auto attachment. */
    fun manualOrder(q:Query,targetMs:Long,knownRatio:Double?,rows:List<Candidate>):List<Int>{
        val base=discoveryOriginal(q)
        val title=key(base.title);val artist=artistKey(DiscoveryVersionTags.strip(base.artist,allowEmpty=true))
        fun identity(r:Candidate):Int{
            val rt=key(originalQuery(Query(r.title,r.artist)).title);val ra=artistKey(r.artist)
            val titleOk=title.isNotBlank()&&(title==rt||cross(title,rt))
            val artistOk=artist.isNotBlank()&&(artist==ra||cross(artist,ra))
            return (if(titleOk)4 else 0)+(if(artistOk)2 else if(artist.isBlank())1 else 0)
        }
        val expected=targetMs.toDouble()*(knownRatio?.takeIf{it.isFinite()&&it in .5..2.0}?:1.0)
        fun durationError(r:Candidate)=if(r.seconds>0&&expected>0)kotlin.math.abs(r.seconds*1000.0-expected) else Double.POSITIVE_INFINITY
        val explicitVersion=key(q.title)!=key(base.title)
        fun exactVersion(r:Candidate):Boolean {
            if(!explicitVersion||artist.isBlank()||!r.synced||expected<=0||durationError(r)>3000)return false
            val rt=key(r.title);val ra=artistKey(r.artist)
            return (rt==key(q.title)||cross(key(q.title),rt))&&(ra==artist||cross(artist,ra))
        }
        return rows.indices.sortedWith(compareByDescending<Int>{exactVersion(rows[it])}.thenByDescending{identity(rows[it])}
            .thenBy{when(candidateTimingAdvice(q,rows[it],targetMs,knownRatio).kind){
                TimingKind.SAME_LENGTH,TimingKind.KNOWN_SPEED->0
                TimingKind.POSSIBLE_SPEED->1
                TimingKind.UNKNOWN->2
                TimingKind.PLAIN->3
            }}.thenBy{durationError(rows[it])}.thenBy{it})
    }
    /** Manual discovery must not stop at an exact name with the wrong recording length. */
    fun manualStop(q:Query,seconds:Long?,rows:List<Candidate>):Boolean{
        if(seconds==null||seconds<=0||artistKey(q.artist).isBlank())return false
        val index=choose(q,seconds,rows)?:return false
        val r=rows[index]
        return r.seconds>0&&kotlin.math.abs(r.seconds-seconds)<=1
    }
    /** Duplicate releases are interchangeable only when their complete timed documents match exactly. */
    fun chooseEquivalentTimed(q:Query,seconds:Long?,rows:List<Candidate>,timed:List<String?>):Int?{
        if(seconds==null||seconds<=0||artistKey(q.artist).isBlank()||rows.size!=timed.size||rows.size>60)return null
        if(manualStop(q,seconds,rows))return choose(q,seconds,rows)
        val candidates=rows.indices.filter{i->
            rows[i].seconds>0&&kotlin.math.abs(rows[i].seconds-seconds)<=1&&
                choose(q,seconds,listOf(rows[i]))==0
        }
        if(candidates.size<2)return null
        val first=timed[candidates.first()]?.takeIf{it.isNotBlank()&&it.length<=200000}?:return null
        return candidates.first().takeIf{candidates.all{i->timed[i]==first}}
    }
    /** Original words may be used for audio alignment, never as evidence of the same timeline.
     * A single unambiguous recording identity is required; conflicting variants stay manual. */
    fun originalTextCandidate(q:Query,rows:List<Candidate>):Int?{
        val base=originalQuery(q);val title=key(base.title);val artist=artistKey(DiscoveryVersionTags.strip(base.artist,allowEmpty=true))
        if(title.isBlank()||artist.isBlank())return null
        return rows.indices.filter{i->val r=rows[i];key(r.title)==title&&artistKey(r.artist)==artist}.singleOrNull()
    }
    /** Duplicate catalogue releases can corroborate the words without corroborating timestamps.
     * Require exact song/artist identity and identical normalized word sequences.
     * Conflicting or missing reference text stays a manual choice. */
    /** Reference text is better evidence for a Russian vocal than a filename.
     * Mixed-language and other scripts retain automatic detection. */
    fun referenceLanguage(lines:List<String>):String{
        var cyr=0;var letters=0
        for(line in lines)for(ch in line.lowercase(Locale.ROOT)){
            if(ch.isLetter()){letters++;if(ch in 'а'..'я'||ch=='ё')cyr++}
        }
        return if(letters>=15&&cyr*100L>=letters*85L)"ru" else "auto"
    }
    fun consensusReference(q:Query,rows:List<Candidate>,texts:List<String?>):String?{
        if(rows.size!=texts.size||rows.size>60)return null
        val base=originalQuery(q);val title=key(base.title);val artist=artistKey(DiscoveryVersionTags.strip(base.artist,allowEmpty=true))
        if(title.isBlank()||artist.isBlank())return null
        val matches=rows.indices.filter{key(rows[it].title)==title&&artistKey(rows[it].artist)==artist}
        if(matches.isEmpty())return null
        val normalized=matches.map{i->
            val raw=texts[i]?.takeIf{it.isNotBlank()&&it.length<=150000}?:return null
            val words=rx12.findAll(raw.lowercase(Locale.ROOT).replace('ё','е')).map{it.value}.toList()
            if(words.size !in 5..8000)return null
            words
        }
        if(normalized.any{it!=normalized.first()})return null
        return texts[matches.first()]
    }
    fun choose(q:Query,seconds:Long?,rows:List<Candidate>):Int?{
        val title=key(q.title);val artist=artistKey(q.artist);val timed=seconds!=null&&seconds>0
        if(title.isBlank())return null
        val found=rows.indices.filter{i->
            val r=rows[i];val rt=key(r.title);val ra=artistKey(r.artist)
            val titleOk=rt==title||(timed&&artist.isNotBlank()&&cross(title,rt))
            val artistOk=artist.isBlank()||artist==ra||(timed&&cross(artist,ra))
            r.synced&&titleOk&&artistOk&&(!timed||kotlin.math.abs(r.seconds-seconds!!)<=3)
        }
        if(found.isEmpty())return null
        if(artist.isBlank()&&(!timed||found.map{artistKey(rows[it].artist)}.distinct().size!=1))return null
        if(!timed)return found.singleOrNull()
        val ranked=found.sortedBy{kotlin.math.abs(rows[it].seconds-seconds!!)}
        return if(ranked.size>1&&kotlin.math.abs(rows[ranked[0]].seconds-seconds!!)==kotlin.math.abs(rows[ranked[1]].seconds-seconds!!))null else ranked.first()
    }
}

internal object DiscoveryVersionTags {
    private const val tag = "(?:sped[ -]?up|speed[ -]?up|slowed(?:[ -]?down)?|nightcore|hardstyle|jump[ -]?style|phonk|reverb|remix|bootleg|ремикс|хардстайл|джампстайл|ускоренная|замедленная|реверб)"
    private val group = "(?:$tag(?:[\\s+&/·–—-]+$tag)*(?:\\s+version)?)"
    private val bracket = Regex("(?iu)\\s*[\\[(]\\s*$group\\s*[\\])]\\s*$")
    private val trailing = Regex("(?iu)(?:^|[\\s+&/·–—-]+)$group\\s*$")
    fun strip(value:String, allowEmpty:Boolean=false):String {
        var result=value.trim()
        repeat(12){
            val next=result.replace(bracket, "").replace(trailing, "").trim(' ', '-', '–', '—', '·', '+', '&', '/')
            if(next==result)return result
            if(next.isBlank()&&!allowEmpty)return value.trim()
            result=next
        }
        return result
    }
}
