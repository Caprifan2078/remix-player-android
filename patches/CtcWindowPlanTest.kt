package app.remix.player

fun main(){
    fun raw(a:Long,b:Long)="["+LyricSync.stamp(a)+"]Первое второе третье\n["+LyricSync.stamp(b)+"]Четвертое пятое шестое"
    val base=raw(1000,4000)
    val expected=listOf(LyricSync.RefinementWindow(1000,4000,listOf("Первое","второе","третье")),LyricSync.RefinementWindow(4000,8000,listOf("Четвертое","пятое","шестое")))
    check(LyricSync.refinementWindows(base,8000)==expected)
    check(LyricSync.refinementWindows(base,0).isEmpty())
    check(LyricSync.refinementWindows(base,900001).isEmpty())
    check(LyricSync.refinementWindows("[offset: 500]\n"+base,8000).isEmpty())
    check(LyricSync.refinementWindows("[offset:0]\n"+base,8000)==expected)
    check(LyricSync.refinementWindows(base.lines().reversed().joinToString("\n"),8000).isEmpty())
    check(LyricSync.refinementWindows(raw(1000,1000),8000).isEmpty())
    check(LyricSync.refinementWindows(base.replace("[00:01.000]","[00:01.000][00:02.000]"),8000).isEmpty())
    check(LyricSync.refinementWindows(base,4200).size==1)
    check(LyricSync.refinementWindows(base,80000).last().end==24000L)
    check(LyricSync.refinementWindows(base.replace("Первое второе третье","Первое — второе ... третье"),8000)==expected)
    check(LyricSync.refinementWindows(base.replace("Первое второе третье","Первое второе"),8000).size==1)
    repeat(2000){i->
        val a=1000L+i*31;val b=a+2000;val duration=b+3000
        val ref=raw(a,b)
        val plan=LyricSync.refinementWindows(ref,duration)
        check(plan.size==2&&plan[0].start==a&&plan[0].end==b&&plan[1].end==duration)
        val first=plan[0].words.mapIndexed{j,w->LyricSync.MeasuredWord(a+j*400L,w)}
        val one=LyricSync.enrich(ref,first)?:error("First pass must enrich")
        val remain=LyricSync.refinementWindows(one.raw,duration)
        check(remain.size==1&&remain[0]==plan[1])
        val second=plan[1].words.mapIndexed{j,w->LyricSync.MeasuredWord(b+j*400L,w)}
        val full=LyricSync.enrich(one.raw,second)?:error("Second pass must enrich")
        check(LyricSync.refinementWindows(full.raw,duration).isEmpty())
        check(full.raw.lineSequence().first()==one.raw.lineSequence().first())
        check(LyricSync.enrich(full.raw,first+second)==null)
    }
    println("PASS: 2000 partial-to-complete lyric refinement cycles; reject offsets, duplicates, unordered/multiple tags; skip complete rows")
}
