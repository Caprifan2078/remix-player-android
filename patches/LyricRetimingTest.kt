package app.remix.player
fun main(){
    val a=LyricRetiming.Anchor(10000,8000);val b=LyricRetiming.Anchor(30000,24000)
    val raw="[ar:Artist]\n[00:10.000]<00:10.000>Первое <00:11.000>слово\n[00:20.000]Повтор\n[00:30.000]Последнее"
    check(LyricRetiming.apply(raw,a,b,30000)=="[ar:Artist]\n[00:08.000]<00:08.000>Первое <00:08.800>слово\n[00:16.000]Повтор\n[00:24.000]Последнее")
    check(LyricRetiming.apply("[offset:1000]\n[00:09.000]Первое\n[00:29.000]Последнее",a,b,30000)=="\n[00:08.000]Первое\n[00:24.000]Последнее")
    check(LyricRetiming.apply(raw,a,b,23000)==null)
    check(LyricRetiming.apply(raw,a,b.copy(originalMs=31000),30000)==null)
    check(LyricRetiming.apply(raw,a,b.copy(measuredMs=8000),30000)==null)
    check(LyricRetiming.apply("[00:00.000]Начало\n"+raw,a.copy(measuredMs=0),b,30000)==null)
    check(LyricRetiming.apply("[offset:1000]\n[offset:1000]\n"+raw,a,b,30000)==null)
    val plain="[00:10.000]Первое\n[00:30.000]Последнее"
    val expected="[00:08.000]Первое\n[00:24.000]Последнее"
    val shifted="[00:09.000]Первое\n[00:29.000]Последнее"
    val cases=listOf<Pair<String,String?>>(
        plain to expected,
        ("[offset:1000]\n"+shifted) to ("\n"+expected),
        ("  [OFFSET: +1000 ] \n"+shifted) to ("\n"+expected),
        plain.replace("Первое","Первое [offset:1000]") to expected.replace("Первое","Первое [offset:1000]"),
        ("[offset:1000]\n[offset:no]\n"+shifted) to null,
        ("[offset:1000]\n[OFFSET: 1000]\n"+shifted) to null,
        ("[offset:99999999999999999999999]\n"+plain) to null,
        ("[offset:0] unexpected\n"+plain) to null
    )
    for((i,case) in cases.withIndex())check(LyricRetiming.apply(case.first,a,b,30000)==case.second){"Offset metadata case $i"}
    repeat(2000){i->
        val x=10000L+i*10;val y=x+20000;val aa=LyricRetiming.Anchor(x,x+500);val bb=LyricRetiming.Anchor(y,y+500)
        val src="["+LyricSync.stamp(x)+"]Первая\n["+LyricSync.stamp(y)+"]Вторая"
        val out="["+LyricSync.stamp(x+500)+"]Первая\n["+LyricSync.stamp(y+500)+"]Вторая"
        check(LyricRetiming.apply(src,aa,bb,60000)==out)
    }
    println("PASS: 2000 measured anchor transforms, word markers, offsets and unsafe-boundary rejection")
}
