package app.remix.player
fun main(){
 data class Song(val id:String,val group:String,val title:String,val artist:String,val album:String="")
 val songs=listOf(Song("a","a","Группа крови","Кино","Звезда"),Song("b","a","Ночной ремикс",""),Song("c","a","Hardstyle",""),Song("d","d","Kukushka","Polina Gagarina"),Song("e","e","Кукушка","Кино"),Song("f","f","Пачка сигарет","Виктор Цой"),Song("g","g","Pachka sigaret","Viktor Tsoy"))
 val index=LibrarySearch(songs,Song::id,Song::group){listOf(it.title,it.artist,it.album)}
 val cases=mapOf("gruppa krovi" to setOf("a"),"kino группа" to setOf("a"),"кукушка" to setOf("d","e"),"kukushka" to setOf("d","e"),"polina гагарина" to setOf("d"),"звезда" to setOf("a"),"zvezda" to setOf("a"),"kino yjxyjq" to setOf("a"),"hardstyle ремикс" to emptySet(),"пачка сигарет" to setOf("f","g"),"pachka sigaret" to setOf("f","g"),"виктор цой" to setOf("f","g"),"unknown" to emptySet())
 for((q,want) in cases){val got=index.find(q).keys;check(got==want){"$q: $got != $want"}}
 val q=LyricsMatch.Query("Группа крови","Кино")
 check(LyricsMatch.variants(q).any{it.title=="Группа крови"&&it.artist=="kino"})
 check(LyricsMatch.variants(q).any{it.title=="gruppa krovi"&&it.artist=="Кино"})
 check(LyricsMatch.variants(q).any{it.title=="gruppa krovi"&&it.artist=="kino"})
 // Regression: a standalone Russian soft/hard sign folds to empty. Narrowing
 // to prior literal matches must not hide a newly valid transliterated match.
 val edgeRows=listOf(Song("1","1","Пьеса",""),Song("2","2","Piano",""),Song("3","3","Съёмка",""),Song("4","4","Summer",""),Song("5","1","Ночной ремикс",""),Song("6","6","Группа крови",""),Song("7","7","Kino",""))
 fun edgeIndex(rows:List<Song>)=LibrarySearch(rows,Song::id,Song::group){listOf(it.title)}
 val incremental=edgeIndex(edgeRows)
 check(incremental.find("ь").keys==setOf("1"))
 val expected=edgeIndex(edgeRows).find("пь")
 check(expected.keys.containsAll(setOf("1","2")))
 check(incremental.find("пь")==expected){"Incremental search lost transliterated result"}
 check(incremental.find("ъ").keys==setOf("3"))
 check(incremental.find("съ")==edgeIndex(edgeRows).find("съ"))
 val queries=listOf("", "ь", "пь", "п", "ъ", "съ", "с", "p", "pi", "piano", "группа", "группа крови", "uhgegf", "группа rhjdb", "ночной", "ремикс", "ремикс ночной", "unknown", "zzyyxxyzz", "kino", "кино", "  ")
 val answers=queries.associateWith{edgeIndex(edgeRows).find(it)}
 val rng=kotlin.random.Random(61)
 repeat(10000){val query=queries[rng.nextInt(queries.size)];check(incremental.find(query)==answers.getValue(query)){"History-dependent search for $query"}}
 val large=List(30000){n->Song("$n","$n","Song $n Artist "+(n%99),"")}
 val fast=edgeIndex(large)
 val miss="zzqzz notpresent"
 val missing=fast.find(miss);check(missing.isEmpty())
 repeat(1000){check(fast.find(miss)===missing)}
 val hit=fast.find("song 123")
 check(hit.isNotEmpty())
 repeat(1000){check(fast.find("song 123")===hit)}
 println("PASS: 10000 mixed queries agree with fresh indexes; 30000-track cache, 1000 repeat misses and hits reuse result")
 println("PASS: 16 general bilingual library and independent query variants")
}
