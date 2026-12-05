package app.remix.player
fun main(){
    val core=LyricBlockTiming
    val raw="[00:01.000]Intro\n[00:04.000]<00:04.000>One <00:05.000>two\n[00:08.000]Middle\n[00:12.000]End\n[00:20.000]Outside"
    fun anchor(x:Long,y:Long)=LyricRetiming.Anchor(x,y)
    val a=core.nudge(4500,100,30000)!!;val b=core.nudge(10500,-100,30000)!!
    check(a==4600L&&b==10400L)
    val result=core.apply(raw,anchor(4000,a),anchor(12000,b),30000)!!
    check(result=="[00:01.000]Intro\n[00:04.600]<00:04.600>One <00:05.325>two\n[00:07.500]Middle\n[00:10.400]End\n[00:20.000]Outside")
    check(core.scale(anchor(4000,1000),anchor(12000,12000),30000)!=null)
    check(core.apply(raw,anchor(4000,1000),anchor(12000,12000),30000)==null)
    check(core.nudge(null,100,30000)==null)
    check(core.nudge(100,Long.MAX_VALUE,30000)==null)
    check(core.nudge(-1,100,30000)==null)
    check(core.nudge(100,100,0)==null)
    var count=0
    for(duration in listOf(1L,100,1000,30000,180000,59_999_999))for(i in 0..999)for(step in listOf(-1000L,-100,-1,0,1,100,1000)){
        val mark=duration*i/999
        val expected=(mark+step).coerceIn(0,duration)
        check(core.nudge(mark,step,duration)==expected)
        count++
    }
    println("PASS: $count precise marker edits, boundary clamps, no invented marks, word preservation, collision preview rejection")
}
