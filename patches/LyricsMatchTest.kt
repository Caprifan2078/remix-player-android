package app.remix.player
fun main(){
    fun r(title:String,artist:String,sec:Long=200,synced:Boolean=true)=LyricsMatch.Candidate(title,artist,sec,synced)
    val q=LyricsMatch.query("t.A.T.u. - Нас не догонят [muzfone.com].mp3","Неизвестный исполнитель")
    check(q.title=="Нас не догонят"&&q.artist=="t.A.T.u."){q}
    check(LyricsMatch.query("-- Song_www_lightaudio_ru.mp3","Unknown artist").title=="Song")
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","t.A.T.u."),r("Нас не догонят","Другой артист")))==0)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят (remix)","t.A.T.u.")))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","t.A.T.u.",220)))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","t.A.T.u.",200,false)))==null)
    val unknown=LyricsMatch.Query("Нас не догонят","")
    check(LyricsMatch.choose(unknown,200,listOf(r("Нас не догонят","t.A.T.u."),r("Нас не догонят","Другой артист")))==null)
    check(LyricsMatch.choose(unknown,null,listOf(r("Нас не догонят","t.A.T.u.")))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","t.A.T.u.",199),r("Нас не догонят","t.A.T.u.",201)))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","Тату")))==0){"Russian artist alias not found"}
    check(LyricsMatch.choose(LyricsMatch.Query("Nas ne dogonyat","Tatu"),200,listOf(r("Нас не догонят","Тату")))==0)
    check(LyricsMatch.choose(LyricsMatch.Query("Нас не догонят","Тату"),200,listOf(r("Nas ne dogonyat","t.A.T.u.")))==0)
    check(LyricsMatch.choose(q,200,listOf(r("Not Gonna Get Us","t.A.T.u.")))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят (remix)","Тату")))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","Тату",220)))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","Тату",200,false)))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","Тату",199),r("Нас не догонят","t.A.T.u.",201)))==null)
    check(LyricsMatch.choose(LyricsMatch.Query("Нас не догонят",""),200,listOf(r("Nas ne dogonyat","Tatu")))==null)
    check(LyricsMatch.choose(q,null,listOf(r("Nas ne dogonyat","Тату")))==null)
    check(LyricsMatch.choose(LyricsMatch.Query("Bohemian Rhapsody","Queen"),355,listOf(r("Bohemian Rhapsody","Queen",355)))==0)
    check(LyricsMatch.choose(LyricsMatch.Query("Кукушка","Кино"),200,listOf(r("Kukushka","Kino")))==0)
    check(LyricsMatch.choose(LyricsMatch.Query("Кукушка","Кино"),200,listOf(r("Kukushka","Другой")))==null)
    check(LyricsMatch.variants(q).any{it.title=="nas ne dogonyat"})
    check(LyricsMatch.variants(LyricsMatch.Query("Nas ne dogonyat","Tatu")).any{it.title=="нас не догонят"&&it.artist=="Тату"})
    check(LyricsMatch.variants(q).size<=4)
    fun decoded(paths:List<String>)=paths.map{java.net.URLDecoder.decode(it,"UTF-8")}
    val mistyped=LyricsMatch.Query("yfc yt ljuyjzn","Тату")
    val manual=decoded(LyricsMatch.discoveryPaths(mistyped,true))
    check(manual.any{it.contains("track_name=нас не догонят")&&it.contains("artist_name=Тату")}){manual}
    check(decoded(LyricsMatch.discoveryPaths(mistyped)).none{it.contains("нас не догонят")})
    check(LyricsMatch.choose(mistyped,200,listOf(r("Нас не догонят","Тату")))==null)
    val remix=LyricsMatch.Query("Песня (remix)","Автор")
    for(qry in listOf(mistyped,remix,q,LyricsMatch.Query("yfc yt ljuyjzn",""))){
        for(mode in listOf(false,true)){
            val paths=LyricsMatch.discoveryPaths(qry,mode)
            check(paths.size<=6&&paths.size==paths.distinct().size)
            check(paths.first().startsWith("search?track_name="))
        }
    }
    val remixPaths=decoded(LyricsMatch.discoveryPaths(remix,true))
    check(remixPaths.contains("search?q=Автор Песня (remix)")&&remixPaths.contains("search?q=Автор Песня"))
    println("PASS: manual keyboard-layout discovery, bounded queries, original/remix fallback and strict automatic identity")
    println("PASS: filenames, bilingual aliases, transliteration, alternate search and safe recording matching")
}
