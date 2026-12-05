package app.remix.player

fun main(){
    val q=LyricsMatch.Query("Example (Hardstyle Remix)","Artist A")
    val wrong=LyricsMatch.Candidate("Example","Artist B",136,true)
    val right=LyricsMatch.Candidate("Example","Artist A",136,true)
    val sameLengthWrong=wrong.copy(seconds=112)
    val wrongTitle=right.copy(title="Other")
    val noArtist=right.copy(artist="")
    check(LyricsMatch.timingAdvice(wrong.seconds,112000,true,null).kind==LyricsMatch.TimingKind.POSSIBLE_SPEED)
    check(LyricsMatch.candidateTimingAdvice(q,wrong,112000,null).kind==LyricsMatch.TimingKind.UNKNOWN)
    check(LyricsMatch.candidateTimingAdvice(q,sameLengthWrong,112000,null).ratio==null)
    check(LyricsMatch.candidateTimingAdvice(q,wrongTitle,112000,136.0/112).kind==LyricsMatch.TimingKind.UNKNOWN)
    check(LyricsMatch.candidateTimingAdvice(q,noArtist,112000,null).ratio==null)
    check(LyricsMatch.candidateTimingAdvice(q,right,112000,null).kind==LyricsMatch.TimingKind.POSSIBLE_SPEED)
    check(LyricsMatch.candidateTimingAdvice(q,right.copy(seconds=112),112000,null).kind==LyricsMatch.TimingKind.SAME_LENGTH)
    check(LyricsMatch.candidateTimingAdvice(q,right.copy(synced=false),112000,null).kind==LyricsMatch.TimingKind.PLAIN)
    check(LyricsMatch.candidateTimingAdvice(q.copy(artist=""),right,112000,null).ratio==null)
    check(LyricsMatch.manualOrder(q,112000,null,listOf(sameLengthWrong,right))==listOf(1,0))
    check(LyricsMatch.timingIdentity(LyricsMatch.Query("Песня","Тату"),LyricsMatch.Candidate("Песня","t.A.T.u.",200,true)))
    val cases=listOf(
        Triple("Нас не догонят Speed Up",false,"Нас не догонят"),
        Triple("Нас не догонят (Speed Up + Reverb)",false,"Нас не догонят"),
        Triple("Нон-стоп - slowed + reverb",false,"Нон-стоп"),
        Triple("Another Love sped-up + reverb",false,"Another Love"),
        Triple("Song [Hardstyle Remix]",false,"Song"),
        Triple("Artist (Remix)",true,"Artist"),
        Triple("Artist Speed Up",true,"Artist"),
        Triple("Speed Up",true,""),
        Triple("Speed Up",false,"Speed Up"),
        Triple("Remix Artist",true,"Remix Artist"),
        Triple("Reverberation",false,"Reverberation"),
        Triple("Song (Live)",false,"Song (Live)"),
        Triple("Song (DJ Name Remix)",false,"Song (DJ Name Remix)"),
        Triple("Song (ремикс) + реверб",false,"Song"),
        Triple("Song (Nightcore) (Reverb)",false,"Song")
    )
    for ((value,empty,expected) in cases) check(DiscoveryVersionTags.strip(value,empty)==expected)
    val version=LyricsMatch.Query("Нас не догонят (Speed Up + Reverb)","Тату Speed Up")
    val first=java.net.URLDecoder.decode(LyricsMatch.discoveryPaths(version).first(),"UTF-8")
    check(first=="search?track_name=Нас не догонят&artist_name=Тату")
    check(LyricsMatch.choose(version,100,listOf(LyricsMatch.Candidate("Нас не догонят","Тату",100,true)))==null)
    val original=LyricsMatch.Query("Нас не догонят","Тату")
    for (seconds in listOf(99L,100L,101L))check(LyricsMatch.candidateTimingAdvice(original,LyricsMatch.Candidate("Нас не догонят","Тату",seconds,true),100000,null).kind==LyricsMatch.TimingKind.SAME_LENGTH)
    check(LyricsMatch.candidateTimingAdvice(original,LyricsMatch.Candidate("Нас не догонят","Другой",100,true),100000,null).kind==LyricsMatch.TimingKind.UNKNOWN)
    // Version metadata in artist is relaxed for text discovery only, never automatic timed attachment.
    val plain=LyricsMatch.Candidate("Нас не догонят","Тату",150,false)
    val unrelated=LyricsMatch.Candidate("Нас не догонят","Другой",100,true)
    val rows=listOf(unrelated,plain)
    val words="один два три четыре пять шесть"
    check(LyricsMatch.manualOrder(version,100000,null,rows)==listOf(1,0))
    check(LyricsMatch.originalTextCandidate(version,rows)==1)
    check(LyricsMatch.consensusReference(version,rows,listOf("другие слова для этой песни",words))==words)
    check(LyricsMatch.choose(version,100,listOf(plain.copy(seconds=100,synced=true)))==null)
    check(LyricsMatch.originalTextCandidate(version.copy(artist="Speed Up"),rows)==null)
    check(LyricsMatch.consensusReference(version,listOf(plain,plain),listOf(words,"раз два три четыре пять"))==null)
    println("PASS identity, discovery, timing and six dirty-artist regression checks")
}
