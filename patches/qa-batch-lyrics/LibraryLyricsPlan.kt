package app.remix.player

/** A catalogue scan proposes changes, never writes tracks or invokes recognition.
 * Match safety is intentionally stricter than manual discovery. */
internal object LibraryLyricsPlan {
    data class Track(val id:String,val title:String,val artist:String,val group:String,val ratio:Double?,val own:String,val effective:String)
    data class Candidate(val title:String,val artist:String,val seconds:Long,val timed:String?,val plain:String?)
    enum class Status { TIMED, WORDS, UNCHANGED, REVIEW, NOT_FOUND, UNREADABLE, NETWORK }
    data class Result(val track:Track,val status:Status,val raw:String?=null)
    fun eligible(t:Track)=t.effective.length<=150_000&&Lrc.parse(t.effective).isEmpty()
    fun hasIdentity(t:Track)=LyricsMatch.query(t.title,t.artist).let{it.title.isNotBlank()&&it.artist.isNotBlank()}
    private fun normalized(s:String)=s.trim().replace(Regex("\\s+")," ")
    private fun reference(c:Candidate)=c.plain?.takeIf{it.isNotBlank()}?:c.timed?.let{LyricDocument.plain(it)}
    private val wordMarker=Regex("""<(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?>""")
    // WordLyrics tolerates malformed input for display. A bulk proposal must not
    // silently promote discarded, clamped or overlapping markers to trusted timing.
    private fun validWords(cue:Lyric,limit:Long,next:Long?):Boolean{
        val markers=wordMarker.findAll(cue.text).toList()
        if(markers.isEmpty())return true
        val words=WordLyrics.parse(cue).words
        if(words.size!=markers.size)return false
        var previous=-1L
        for((i,m) in markers.withIndex()){
            val seconds=m.groupValues[2].toInt()
            if(seconds>=60)return false
            val ms=m.groupValues[1].toLong()*60000+seconds*1000+m.groupValues[3].padEnd(3,'0').toLong()+cue.offset
            if(ms !in cue.ms..limit||ms<=previous||next!=null&&ms>=next||words[i].ms!=ms)return false
            previous=ms
        }
        return true
    }
    private fun checked(raw:String?,duration:Long):String?{
        if(raw.isNullOrBlank()||raw.length>150_000||raw.count{it=='\n'}>=1000)return null
        val cues=Lrc.parse(raw)
        if(cues.isEmpty()||cues.withIndex().any{(i,cue)->cue.ms !in 0..duration||!validWords(cue,duration,cues.getOrNull(i+1)?.ms)})return null
        // Never drop existing untimed lines or assume a malformed timestamp is valid.
        if(LyricDocument.rows(raw,cues).any{it.ms==null&&it.text.isNotBlank()})return null
        return raw
    }
    fun propose(t:Track,duration:Long,rows:List<Candidate>,incomplete:Boolean):Result{
        fun result(s:Status,raw:String?=null)=Result(t,s,raw)
        if(!eligible(t))return result(Status.UNCHANGED)
        if(duration !in 5_000L..Lrc.MAX_MS)return result(Status.UNREADABLE)
        if(incomplete||rows.size>60)return result(Status.NETWORK)
        if(rows.isEmpty())return result(Status.NOT_FOUND)
        val q=LyricsMatch.query(t.title,t.artist)
        if(q.artist.isBlank()||q.title.isBlank())return result(Status.REVIEW)
        val matches=rows.map{LyricsMatch.Candidate(it.title,it.artist,it.seconds,it.timed!=null)}
        val index=LyricsMatch.choose(q,kotlin.math.round(duration/1000.0).toLong(),matches)
        // An unknown remix cannot inherit an original timeline merely because both have the same title.
        // Known locally derived tempo variants may still be reviewed individually.
        val exact=if(index!=null&&t.id==t.group&&t.ratio==null&&LyricsMatch.manualStop(q,kotlin.math.round(duration/1000.0).toLong(),matches))rows[index]else null
        val timed=exact?.takeIf{it.seconds in 5..86400&&kotlin.math.abs(it.seconds*1000-duration)<=1000}?.let{candidate->
            checked(candidate.timed,duration)?.takeIf{raw->candidate.plain.isNullOrBlank()||normalized(LyricDocument.plain(raw))==normalized(candidate.plain)}
        }
        if(timed!=null&&(t.effective.isBlank()||normalized(LyricDocument.plain(timed))==normalized(t.effective)))return result(Status.TIMED,timed)
        if(t.effective.isNotBlank())return result(Status.REVIEW)
        val words=LyricsMatch.consensusReference(q,matches,rows.map(::reference))
        // Plain words have no implied temporal alignment, even for an original/remix match.
        if(words!=null&&words.isNotBlank()&&words.length<=150_000&&Lrc.parse(words).isEmpty())return result(Status.WORDS,words)
        return result(Status.REVIEW)
    }
    fun canApply(result:Result,live:Track)=result.raw!=null&&result.track==live&&eligible(live)&&result.status in setOf(Status.TIMED,Status.WORDS)
}
