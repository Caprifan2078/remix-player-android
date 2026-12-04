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
    println("PASS 11 timing identity checks; wrong artist, unknown artist and wrong title cannot suggest tempo")
}
