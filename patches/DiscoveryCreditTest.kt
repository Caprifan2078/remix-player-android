package app.remix.player
fun main(){
 val cases=listOf(LyricsMatch.Query("КИПЕЛОВ - Я СВОБОДЕН [YaaTolyaa Remix]","YaaTolyaa") to LyricsMatch.Query("Я СВОБОДЕН","КИПЕЛОВ"),LyricsMatch.Query("Artist - Song (DJ X remix)","DJ X") to LyricsMatch.Query("Song","Artist"),LyricsMatch.Query("Artist - Song (DJ X remix)","Other") to LyricsMatch.Query("Artist - Song","Other"),LyricsMatch.Query("Artist - Song (DJ X remix)","Artist") to LyricsMatch.Query("Artist - Song","Artist"))
 for((q,wanted) in cases){check(LyricsMatch.discoveryOriginal(q)==wanted); for(manual in listOf(false,true)){val paths=LyricsMatch.discoveryPaths(q,manual).map{java.net.URLDecoder.decode(it,"UTF-8")};check(paths.contains("search?track_name=${wanted.title}&artist_name=${wanted.artist}"));check(paths.size<=6&&paths.size==paths.distinct().size)}}
 val q=cases.first().first
 val wrong=LyricsMatch.Candidate("Я СВОБОДЕН","YaaTolyaa",142,true)
 val right=LyricsMatch.Candidate("Я свободен","Кипелов",429,true)
 check(LyricsMatch.manualOrder(q,142000,null,listOf(wrong,right)).first()==1)
 check(LyricsMatch.choose(q,142,listOf(right,wrong))==null)
 repeat(2000){i-> val q=LyricsMatch.Query("Artist $i - Song $i (DJ $i Remix)","DJ $i");val expected=LyricsMatch.Query("Song $i","Artist $i");check(LyricsMatch.discoveryOriginal(q)==expected);check(LyricsMatch.discoveryOriginal(q.copy(artist="Unrelated"))==LyricsMatch.Query("Artist $i - Song $i","Unrelated"));check(LyricsMatch.choose(q,142,listOf(LyricsMatch.Candidate(expected.title,expected.artist,142,true)))==null)}
 println("PASS: 6000 discovery / strict-identity checks plus recorded remixer case")
}
