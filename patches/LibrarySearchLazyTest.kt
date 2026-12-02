package app.remix.player
import kotlin.random.Random
import kotlin.system.measureNanoTime
fun main(){
    data class Song(val id:String,val group:String,val title:String,val artist:String)
    val titles=listOf("Верните в моду любовь","Artist_Song.mp3","Ёлка","Queen of Hearts","Бэд Кёрт","Hardstyle remix","ь ъ","Straße","İstanbul","Песня","Love","音楽")
    val rng=Random(132)
    fun song(i:Int)=Song("$i","${i-i%3}",titles[i%titles.size]+" "+(i%127),titles[(i/7)%titles.size])
    val songs=List(60000,::song)
    val fields:(Song)->List<String> = {s-> val q=LyricsMatch.query(s.title,s.artist);listOf(s.title,s.artist,q.title,q.artist,LyricsMatch.artistPlaylistKey(q.artist))}
    var calls=0
    val lazy=LibrarySearch(songs,Song::id,Song::group){calls++;fields(it)}
    check(calls==0){"Index normalized metadata before any search"}
    for(q in listOf(""," ","...","!!!","\t"))check(lazy.find(q).size==20000)
    check(calls==0){"Blank search triggered metadata work"}
    check(lazy.find("Hardstyle").isNotEmpty());check(calls==60000)
    lazy.find("Песня");lazy.find("");check(calls==60000)
    val queries=listOf("","!","любовь","вер","верните","верните в","Hardstyle","hardstyle remix","artist","Artist Song","ь","ъ","y","i","ё","елка","Ёлка","ghbdtn","песня","Queen","queen hearts","音","Straße","İs","love","kjdm","Бэд Кёрт","bad curt")
    repeat(40){round->
        val sample=List(300){song(it+round*3)}
        val a=OldLibrarySearch(sample,Song::id,Song::group,fields)
        val b=LibrarySearch(sample,Song::id,Song::group,fields)
        repeat(50){
            val q=queries.random(rng)
            check(a.find(q).toString()==b.find(q).toString()){ "Mismatch: $q" }
        }
    }
    fun startup(old:Boolean):Long=measureNanoTime{if(old){check(OldLibrarySearch(songs,Song::id,Song::group,fields).find("").size==20000)}else{check(LibrarySearch(songs,Song::id,Song::group,fields).find("").size==20000)}}
    repeat(2){startup(true);startup(false)}
    val a=LongArray(5);val b=LongArray(5);repeat(5){i->a[i]=startup(true);b[i]=startup(false)};a.sort();b.sort()
    println("Empty query 60k tracks: old=${a[2]/1e6}ms new=${b[2]/1e6}ms speedup=${a[2].toDouble()/b[2]}")
    println("PASS: 2000 old/new search comparisons; zero metadata calls before real query; all 60000 indexed once")
}
