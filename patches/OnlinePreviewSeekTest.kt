package app.remix.player

fun main(){
    val a=OnlinePreviewSeek();a.begin()
    check(a.change(750,10000,true)==null)
    check(a.display(2000,10000)==null)
    check(a.end(750,10000)==7500L)
    check(a.display(7500,10000)==750)
    check(a.change(500,10000,true)==5000L)
    check(a.change(500,10000,false)==null)
    val r=kotlin.random.Random(172)
    repeat(10000){
        val gate=OnlinePreviewSeek()
        val duration=r.nextLong(1,Long.MAX_VALUE)
        val progress=r.nextInt(-200,1201)
        val expected=java.math.BigInteger.valueOf(duration).multiply(java.math.BigInteger.valueOf(progress.coerceIn(0,1000).toLong())).divide(java.math.BigInteger.valueOf(1000)).toLong()
        val tick=r.nextLong(0,duration)
        gate.begin()
        check(gate.change(progress,duration,true)==null)
        check(gate.display(tick,duration)==null)
        check(gate.change(progress,duration,false)==null)
        check(gate.end(progress,duration)==expected)
        check(gate.end(progress,duration)==null)
        check(gate.change(progress,duration,true)==expected)
        check(gate.change(progress,0,true)==null)
        gate.begin();check(gate.end(progress,0)==null)
        check(gate.change(progress,duration,true)==expected)
        check(gate.display(tick,duration) in 0..1000)
    }
    println("PASS: drag and accessibility reproduction; 10000 randomized seek/refresh/stale-duration cycles")
}
