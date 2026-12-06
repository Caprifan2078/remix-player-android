package app.remix.player
fun main(){
    offsetBoundaries()
    fun a(x:Long,y:Long)=LyricRetiming.Anchor(x,y)
    val src="[ar:Artist]\n[00:02.000]Intro\n[00:10.000]<00:10.000>One <00:11.000>two\n[00:16.000]Middle\n[00:22.000]<00:22.000>End <00:23.000>word\n[00:35.000]Next\n[00:50.000]Last"
    val wanted="[ar:Artist]\n[00:02.000]Intro\n[00:08.000]<00:08.000>One <00:08.500>two\n[00:11.000]Middle\n[00:14.000]<00:14.000>End <00:14.500>word\n[00:35.000]Next\n[00:50.000]Last"
    val got=LyricBlockTiming.apply(src,a(10000,8000),a(22000,14000),60000)
    check(got==wanted){got.toString()}
    val second=LyricBlockTiming.apply(got!!,a(35000,32000),a(50000,42000),60000)!!
    check(second.substringBefore("[00:32.000]")==wanted.substringBefore("[00:35.000]"))
    check(LyricBlockTiming.apply(src,a(10000,2000),a(22000,8000),60000)==null)
    check(LyricBlockTiming.apply(src,a(10000,29000),a(22000,34700),60000)==null)
    check(LyricBlockTiming.apply(src,a(10000,8000),a(22000,14000),40000)==null)
    check(LyricBlockTiming.apply(src.replace("[00:16.000]","[00:16.000][00:17.000]"),a(10000,8000),a(22000,14000),60000)==null)
    check(LyricBlockTiming.apply(src.replace("<00:11.000>","<00:61.000>"),a(10000,8000),a(22000,14000),60000)==null)
    val shifted="[offset:1000]\n"+src
    val offsetResult=LyricBlockTiming.apply(shifted,a(11000,9000),a(23000,15000),61000)
    check(offsetResult=="[offset:1000]\n"+wanted)
    check(LyricBlockTiming.apply("[offset:1000]\n"+shifted,a(11000,9000),a(23000,15000),61000)==null)
    var count=0
    for(i in 0..999)for(ratio in listOf(.25,.5,.75,1.0,1.5,2.0,4.0)){
        val x=10000L+i*10;val y=x+4000;val z=x+2000;val start=8000L+i*10
        val raw="[00:01.000]before\n[${LyricSync.stamp(x)}]one\n[${LyricSync.stamp(z)}]two\n[${LyricSync.stamp(y)}]three\n[01:00.000]after"
        val result=LyricBlockTiming.apply(raw,a(x,start),a(y,start+(4000*ratio).toLong()),70000)!!
        check(result=="[00:01.000]before\n[${LyricSync.stamp(start)}]one\n[${LyricSync.stamp(start+(2000*ratio).toLong())}]two\n[${LyricSync.stamp(start+(4000*ratio).toLong())}]three\n[01:00.000]after")
        count++
    }
    println("PASS: $count independently scaled blocks, neighboring lines unchanged, offset and word tags preserved, boundary/malformed rejection")
}

private fun offsetBoundaries(){
    fun a(x:Long,y:Long)=LyricRetiming.Anchor(x,y)
    val src="[00:02.000]Intro\n[00:10.000]One [offset:1000]\n[00:16.000]Middle\n[00:22.000]End\n[00:35.000]Next"
    val expected="[00:02.000]Intro\n[00:08.000]One [offset:1000]\n[00:11.000]Middle\n[00:14.000]End\n[00:35.000]Next"
    check(LyricBlockTiming.apply(src,a(10000,8000),a(22000,14000),60000)==expected){"literal lyric offset changed anchor identity"}
    var count=1
    for(i in -100..100)for(tag in listOf("[offset:$i]","[OFFSET: $i ]","  [offset: $i]  ","\t[Offset:$i\t]")){
        check(LyricBlockTiming.apply(tag+"\n"+src,a(10000L+i,8000L+i),a(22000L+i,14000L+i),60000)==tag+"\n"+expected);count++
    }
    for(tag in listOf("[offset:]","[offset:abc]","[offset:999999999999999999999]","[offset:60000000]","[offset:0] trailing","[offset:0]\n[offset:0]")){
        check(LyricBlockTiming.apply(tag+"\n"+src,a(10000,8000),a(22000,14000),60000)==null);count++
    }
    println("PASS $count offset and exact preservation cases")
}
