package app.remix.player
fun main(){
    val cases=listOf(
        LyricsMatch.Query("Кукушка (Hardstyle Remix)","Виктор Цой") to "search?track_name=kukushka&artist_name=viktor tsoy",
        LyricsMatch.Query("Нон стоп (remix)","Пошлая Молли") to "search?track_name=non stop&artist_name=poshlaya molli",
        LyricsMatch.Query("Нас не догонят (sped up)","Тату") to "search?track_name=nas ne dogonyat&artist_name=t.A.T.u.",
        LyricsMatch.Query("Kukushka (remix)","Kino") to "search?track_name=кукушка&artist_name=кино"
    )
    for((q,wanted) in cases){
        val paths=LyricsMatch.discoveryPaths(q,true).map{java.net.URLDecoder.decode(it,"UTF-8")}
        check(wanted in paths){"Lost bilingual fallback: $wanted; $paths"}
        check(paths.size<=6&&paths.size==paths.distinct().size)
    }
    val mistyped=LyricsMatch.Query("yfc yt ljujyzn","Тату")
    check(LyricsMatch.discoveryPaths(mistyped,true).map{java.net.URLDecoder.decode(it,"UTF-8")}.any{it.contains("track_name=нас не догонят")&&it.contains("artist_name=Тату")})
    val remix=LyricsMatch.Query("Песня (remix)","Автор")
    val paths=LyricsMatch.discoveryPaths(remix,true).map{java.net.URLDecoder.decode(it,"UTF-8")}
    check("search?q=Автор Песня (remix)" in paths&&"search?q=Автор Песня" in paths)
    println("PASS: bilingual remix fallback and legacy keyboard/structured/generic queries within six-request budget")
}
