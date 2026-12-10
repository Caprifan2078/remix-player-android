package app.remix.player

fun main(){
    val titles=listOf("Neon (Jumpstyle)","Neon [jump style]", "Neon | jumpstyle", "Neon ✦ (Jumpstyle + Reverb)", "Neon - Jumpstyle Remix", "Neon (Slowed + Reverb)", "Neon (Sped Up)", "Neon [Hardstyle Remix]", "Neon [Remix]", "Neon | Reverb")
    fun paths(q:LyricsMatch.Query)=LyricsMatch.discoveryPaths(q,true).map{java.net.URLDecoder.decode(it,"UTF-8")}
    for(title in titles){
        val q=LyricsMatch.Query(title,"Artist")
        val results=paths(q)
        check(results.any{it=="search?track_name=Neon&artist_name=Artist"}){"$title -> $results"}
        check(results.size<=6&&results.size==results.distinct().size)
        check(LyricsMatch.choose(q,180,listOf(LyricsMatch.Candidate("Neon","Artist",180,true)))==null){"Original timing was attached to $title"}
    }
    val combined=LyricsMatch.query("Tatu - Nas ne dogonyat (Hardstyle Remix)","unknown artist")
    check(combined.artist=="Tatu"&&combined.title=="Nas ne dogonyat (Hardstyle Remix)"){combined}
    check(paths(combined).any{it.contains("track_name=нас не догонят")&&it.contains("artist_name=Тату")}){paths(combined)}
    check(LyricsMatch.choose(combined,200,listOf(LyricsMatch.Candidate("Нас не догонят","Тату",200,true)))==null)
    val punct=LyricsMatch.Query("Falling ✦ Stars","The • Artist")
    check(paths(punct).any{it=="search?track_name=Falling Stars&artist_name=The Artist"})
    val noisy=LyricsMatch.Query("~~~Falling, .. Stars~~~ (Jumpstyle)","The, ~~ Artist")
    val noisyPaths=paths(noisy)
    check(noisyPaths.any{it=="search?track_name=Falling Stars&artist_name=The Artist"}){noisyPaths}
    check(noisyPaths.indexOf("search?track_name=Falling Stars&artist_name=The Artist") in 0..1){noisyPaths}
    check(LyricsMatch.discoveryPaths(noisy,false).map{java.net.URLDecoder.decode(it,"UTF-8")}.indexOf("search?track_name=Falling Stars&artist_name=The Artist") in 0..1)
    check(LyricsMatch.choose(noisy,180,listOf(LyricsMatch.Candidate("Falling Stars","The Artist",180,true)))==null)
    val dots=paths(LyricsMatch.Query("Mr. Brightside","The Killers"))
    check(dots.any{it=="search?track_name=Mr Brightside&artist_name=The Killers"})
    check(dots.any{it=="search?track_name=Mr. Brightside&artist_name=The Killers"})
    val waves=paths(LyricsMatch.Query("〜 Neon ～","Artist"))
    check(waves.any{it=="search?track_name=Neon&artist_name=Artist"})
    val live=LyricsMatch.Query("Neon (Live)","Artist")
    check(LyricsMatch.originalQuery(live).title=="Neon (Live)")
    println("PASS jumpstyle and decorative discovery; bounded requests and strict version identity")
}
