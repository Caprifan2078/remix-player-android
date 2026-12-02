package app.remix.player
import kotlin.random.Random
import kotlin.system.measureNanoTime
fun main(){
    val rng=Random(134)
    fun compare(rows:List<String>,heard:List<LyricSync.MeasuredWord>,duration:Long){
        val a=OldAutoLyricAlignment.align(rows,heard,duration)
        val b=AutoLyricAlignment.align(rows,heard,duration)
        check(a.toString()==b.toString()){ "alignment mismatch: $a != $b" }
    }
    repeat(1200){i->
        val vocabulary=List(if(i%4==0)6 else 80){"слово$it"}
        val rows=List(rng.nextInt(1,16)){List(rng.nextInt(3,18)){vocabulary.random(rng)}.joinToString(" ")}
        val words=rows.flatMap{it.split(' ')}.toMutableList()
        when(i%6){1->words.add(rng.nextInt(words.size),"лишнее");2->words.removeAt(rng.nextInt(words.size));3->words[rng.nextInt(words.size)]="ошибка";4->words.addAll(words.take(5));else->Unit}
        var ms=100L
        val heard=words.map{word->ms+=if(i%7==0)rng.nextInt(0,2)*100L else rng.nextInt(40,400).toLong();LyricSync.MeasuredWord(ms,word)}
        compare(rows,heard,ms+1000)
    }
    val rows=List(200){line->List(20){word->"слово${line*20+word}"}.joinToString(" ")}
    val heard=rows.flatMap{it.split(' ')}.mapIndexed{i,w->LyricSync.MeasuredWord(i*100L,w)}
    check(OldAutoLyricAlignment.align(rows,heard,500000)==null)
    val aligned=AutoLyricAlignment.align(rows,heard,500000)?:error("Sparse long transcript rejected")
    check(aligned.wordLevel&&aligned.words==4000&&aligned.lines==200)
    val marks=Regex("<([0-9]+):([0-5][0-9])\\.([0-9]{3})>").findAll(aligned.raw).map{m->m.groupValues[1].toLong()*60000+m.groupValues[2].toLong()*1000+m.groupValues[3].toLong()}.toList()
    check(marks==heard.map{it.ms})
    val repeated=List(200){List(20){"слово"}.joinToString(" ")}
    val ambiguous=List(8000){LyricSync.MeasuredWord(it*100L,"слово")}
    val elapsed=measureNanoTime{check(AutoLyricAlignment.align(repeated,ambiguous,900000)==null)}
    check(elapsed<5_000_000_000L){"Repeated transcript budget too slow"}
    try{Thread.currentThread().interrupt();check(runCatching{AutoLyricAlignment.align(rows,heard,500000)}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    println("PASS: 1200 exact old/new comparisons; 4000 measured words across 200 lines recovered beyond previous cap; ambiguous transcript rejected in ${elapsed/1e6}ms; cancellation")
}
