package app.remix.player

fun main(){
    val raw="[ar:Автор]\n[offset:500]\n[00:02.000]<00:02.000>Первое слово\nобычная строка\n[00:08.000]последняя строчка"
    val hits=TranscriptSearch.search(raw,"обычная строка")
    check(hits.total==1&&hits.hits.single().ms==null){"Untimed line missing or assigned time: $hits"}
    check(TranscriptSearch.search(raw,"слово обычная").hits.single().ms==2500L)
    check(TranscriptSearch.search(raw,"строка последняя").hits.single().ms==null)
    check(TranscriptSearch.search(raw,"слово последняя").total==0)
    check(TranscriptSearch.search(raw,"последняя").hits.single().ms==8500L)
    check(TranscriptSearch.search(raw,"Автор").total==0)
    check(TranscriptSearch.search(raw,"offset 500").total==0)
    check(LyricDocument.plain(raw)=="Первое слово\nобычная строка\nпоследняя строчка")
    val pure="[ar:Автор]\n[00:10.000]последняя\n[00:03.000][00:06.000]начало"
    check(LyricDocument.plain(pure)=="начало\nначало\nпоследняя")
    check(TranscriptSearch.search(pure,"начало").hits.map{it.ms}==listOf(3000L,6000L))
    check(TranscriptSearch.search(pure,"начало последняя").hits.single().ms==6000L)
    check(LyricDocument.plain("простая\nстрока")=="простая\nстрока")
    check(TranscriptSearch.search("простая\nстрока","простая строка").hits.single().ms==null)
    repeat(200){i->
        val text=(0 until 60).joinToString("\n"){n->if(n%3==0)"[00:${n.toString().padStart(2,'0')}.000]свет $i" else "свет $i"}
        val all=TranscriptSearch.search(text,"свет $i",100)
        check(all.total==60&&all.hits.size==60)
        check(all.hits.map{it.ms}==(0 until 60).map{if(it%3==0)it*1000L else null})
        val page=TranscriptSearch.search(text,"свет $i",10,30)
        check(page.total==60&&page.hits==all.hits.subList(30,40))
        check(LyricDocument.plain(text).lines().size==60)
    }
    val metadataStress="[ar:abc]".repeat(30000)+"\n[00:01.000]текст\nобычная строка"
    check(TranscriptSearch.search(metadataStress,"abc").total==0)
    check(TranscriptSearch.search(metadataStress,"обычная строка").hits.single().ms==null)
    check(LyricDocument.plain(metadataStress)=="текст\nобычная строка")
    println("PASS: 30000 consecutive metadata tags without recursion")
    println("PASS: mixed timed/untimed search and plain export, exact timestamp controls, 200 mixed documents / 12000 hits and pagination")
}
