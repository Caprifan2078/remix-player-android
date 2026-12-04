package app.remix.player

fun main(){
    data class Track(val id:String,val group:String,val name:String)
    val tracks=listOf(
        Track("a","a","Луна"),
        Track("as","a","Луна (Sped-Up)"),
        Track("an","a","Луна (Nightcore)"),
        Track("al","a","Луна (Slowed + Reverb)"),
        Track("ah","a","Луна (Hardstyle Remix)"),
        Track("ap","a","Луна (Phonk)"),
        Track("b","b","Звёзды"),
        Track("bs","b","Звёзды (ускоренная версия)"),
        Track("c","c","Speedway")
    )
    val search=LibrarySearch(tracks,Track::id,Track::group){listOf(it.name)}
    fun versions(q:String)=search.find(q).values.flatMap{it.versions}.map{it.id}.toSet()
    for(q in listOf("speedup","speed up","sped-up","спидап","ускоренная","ускоренный")){
        check(versions(q)==setOf("as","bs")){"Alias mismatch: $q -> "+versions(q)}
        check(versions("луна $q")==setOf("as")){"Original + version mismatch: $q"}
    }
    check(versions("луна найткор")==setOf("an"))
    check(versions("луна замедленная")==setOf("al"))
    check(versions("луна замедленный")==setOf("al"))
    check(versions("луна наиткор")==setOf("an"))
    check(versions("луна хардстайл ремикс")==setOf("ah"))
    check(versions("луна фонк")==setOf("ap"))
    check(search.find("speedway").keys==setOf("c"))
    check(search.find("луна").getValue("a").versions.size==5)
    check(search.find("луна speedup").getValue("a").originalMatches==false)
    check(search.find("луна hardstyle speedup").isEmpty())
    check(search.browse().size==3)
    println("PASS bilingual version aliases, scoped remix selection and ordinary metadata search")
}
