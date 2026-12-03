package app.remix.player
import java.io.File
fun main(args:Array<String>){
    val excerpt=File(args.single()).readText()
    val timed="[offset:500]\n[00:02.000]<00:02.000>Гостиная <00:02.500>Анны Павловны\n[00:05.000]начала понемногу наполняться.\n[00:12.000]Пьер посмотрел на князя Андрея."
    val a=TranscriptSearch.search(timed,"АННЫ павловны начала")
    check(a.total==1&&a.hits.single().ms==3000L&&a.hits.single().line==1)
    check(TranscriptSearch.search(timed,"Павловны").hits.single().ms==2500L)
    check(TranscriptSearch.search(timed,"Пьер").hits.single().ms==12500L)
    check(TranscriptSearch.search(timed,"Гостиная").hits.single().ms==2500L)
    val marked="[00:10.000]Привет <00:11.500>мир <00:12.000>мир"
    check(TranscriptSearch.search(marked,"мир").hits.map{it.ms}==listOf(11500L,12000L))
    check(TranscriptSearch.search(timed,"00 02").total==0)
    check(TranscriptSearch.search("Ёлка, ель.\nВсё хорошо", "ЕЛКА ель всё").total==1)
    check(TranscriptSearch.search("мир мир мир", "мир мир").total==2)
    check(TranscriptSearch.search("мирный мир", "мир").total==1)
    check(TranscriptSearch.search(excerpt,"Гостиная Анны Павловны").hits.single().ms==null)
    check(TranscriptSearch.search(excerpt,"Пьер посмотрел на князя Андрея").total==1)
    check(TranscriptSearch.search(excerpt,"несуществующая фраза").total==0)
    val large=excerpt.repeat(500)
    check(large.length<=500000)
    val start=System.nanoTime();val b=TranscriptSearch.search(large,"Пьер посмотрел на князя Андрея",30)
    check(b.total==500&&b.hits.size==30&&b.hits.all{it.ms==null})
    println("Literary stress: ${large.length} chars, ${b.total} hits, ${(System.nanoTime()-start)/1e6} ms")
    val repetitive="мир ".repeat(100000)
    check(TranscriptSearch.search(repetitive,"мир мир мир нет").total==0)
    check(TranscriptSearch.search(repetitive,"мир мир мир").total==99998)
    check(runCatching{TranscriptSearch.search("a","!!!")}.exceptionOrNull() is IllegalArgumentException)
    check(runCatching{TranscriptSearch.search("a".repeat(500001),"a")}.exceptionOrNull() is IllegalArgumentException)
    try{Thread.currentThread().interrupt();check(runCatching{TranscriptSearch.search(large,"Пьер")}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    repeat(2000){i->
        val ms=i%10*1000L;val sec=i%10
        val raw="[00:0$sec.000]<00:0$sec.000>Первое <00:0$sec.500>второе третье"
        check(TranscriptSearch.search(raw,"второе третье").hits.single().ms==ms+500)
        check(TranscriptSearch.search(raw,"третье").hits.single().ms==ms)
    }
    println("PASS: literary phrase, cross-line, exact word, timed/untimed, bounded hits, repeated text, cancellation and 4000 measured/fallback searches")
}
