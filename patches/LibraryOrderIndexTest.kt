package app.remix.player

import java.util.Locale
import kotlin.random.Random
import kotlin.system.measureNanoTime

fun main(){
    data class Song(val id:Int,val title:String,val artist:String)
    val rng=Random(131)
    val titles=listOf("Ёлка","Елка","İstanbul","A","a","БЭД КЁРТ","Нас не догонят","ß","SS","𝄞","เพลง","Nightcore")
    val artists=listOf("","QA","Artist","T.A.T.u.","Пошлая Молли","Björk","Бэд Кёрт")
    fun old(songs:List<Song>,mode:Int)=when(mode){
        1->songs.sortedWith(compareBy({it.title.lowercase(Locale.ROOT)},{it.artist.lowercase(Locale.ROOT)}))
        2->songs.sortedWith(compareBy({it.artist.lowercase(Locale.ROOT)},{it.title.lowercase(Locale.ROOT)}))
        3->songs.asReversed()
        4->songs.sortedWith(compareByDescending<Song>{it.title.lowercase(Locale.ROOT)}.thenBy{it.artist.lowercase(Locale.ROOT)})
        else->songs
    }
    repeat(200){round->
        val songs=List(rng.nextInt(0,800)){Song(it,titles.random(rng)+if(round%2==0)"" else rng.nextInt(40),artists.random(rng))}
        val index=LibraryOrderIndex(songs,Song::title,Song::artist)
        for(mode in 0..4){
            val expected=old(songs,mode)
            check(index.ordered(mode)==expected)
            val include:(Song)->Boolean={it.id%5==round%5||it.title.contains("a")}
            check(index.ordered(mode).filter(include)==old(songs.filter(include),mode))
            if(mode in listOf(1,2,4))check(index.ordered(mode)===index.ordered(mode))
        }
    }
    var calls=0
    val cache=CurrentMetadataCache{t:String,a:String->calls++;LyricsMatch.query(t,a)}
    val first=cache.get("Artist_Song.mp3","Artist")
    repeat(10000){check(cache.get("Artist_Song.mp3","Artist")===first)}
    check(calls==1)
    check(cache.get("Artist_Song.mp3","Different")==LyricsMatch.query("Artist_Song.mp3","Different"))
    check(cache.get("Other song","Different")==LyricsMatch.query("Other song","Different"))
    check(calls==3)
    val songs=List(60000){Song(it,titles.random(rng)+" "+rng.nextInt(8000),artists.random(rng))}
    val index=LibraryOrderIndex(songs,Song::title,Song::artist)
    fun batch(useIndex:Boolean):Long{
        var total=0L
        val elapsed=measureNanoTime{repeat(6){i->val mode=listOf(1,2,4)[i%3];val include:(Song)->Boolean={it.id%7!=i};val sorted=if(useIndex)index.ordered(mode).filter(include)else old(songs.filter(include),mode);total+=sorted.first().id.toLong()+sorted.last().id+sorted.size}}
        check(total>0);return elapsed
    }
    repeat(2){batch(false);batch(true)}
    val a=LongArray(5);val b=LongArray(5)
    repeat(5){i->if(i%2==0){a[i]=batch(false);b[i]=batch(true)}else{b[i]=batch(true);a[i]=batch(false)}};a.sort();b.sort()
    println("Median six filter/sort operations, 60k tracks: old=${a[2]/1e6}ms new=${b[2]/1e6}ms speedup=${a[2].toDouble()/b[2]}")
    println("PASS: 1000 stable Unicode sort comparisons + filtered equivalence, 10000 metadata ticks and invalidation")
}
