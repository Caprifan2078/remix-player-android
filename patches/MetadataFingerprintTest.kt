package app.remix.player
import java.security.MessageDigest
import java.nio.ByteBuffer
fun main(){
    val titles=listOf("Две тысячи ярдов Верните в моду любовь (Hardstyle Remix)","ПОШЛАЯ МОЛЛИ — Песня","01t.A.T.u. Нас не догонят","Artist_Song.mp3","QA UI synthetic","Queen of Hearts","www_site_ru_My Song [Nightcore]","01 - Track Name (Sped Up) [Remix]","【Cover】 Песня","Песня (ремикс)","ghbdtn vbh","Ёлка - Море")
    val artists=listOf("","QA","Artist","Queen","t.A.T.u.","Пошлая Молли","неизвестный исполнитель","Бэд Кёрт","Unknown artist","Две тысячи ярдов")
    val digest=MessageDigest.getInstance("SHA-256")
    fun add(s:String){val b=s.toByteArray(Charsets.UTF_8);digest.update(ByteBuffer.allocate(4).putInt(b.size).array());digest.update(b)}
    repeat(10000){i->
        val t=titles[i%titles.size]+" "+i;val a=artists[(i/7)%artists.size]
        val q=LyricsMatch.query(t,a);add(q.title);add(q.artist);add(LyricsMatch.key(t));add(LyricsMatch.artistPlaylistKey(a));add(LyricsMatch.originalQuery(q).title)
        if(i<120){val paths=LyricsMatch.discoveryPaths(q,true);add(paths.size.toString());paths.forEach(::add)}
    }
    val actual=digest.digest().joinToString(""){"%02x".format(it.toInt() and 255)}
    check(actual=="b8995bc7829540463dafa52c90396561d400d1a50a706c4e004889f35124e2a4"){"Metadata regression: "+actual}
    println("PASS: 10000 metadata cases and 120 discovery plans match the QA121 baseline fingerprint")
}
