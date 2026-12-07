package app.remix.player
fun main(){
    fun old(primary:Long,preview:Long,elapsed:Long)=kotlin.math.abs(primary-preview)<=250||elapsed>=1000
    check(old(300,2200,1000))
    check(HandoffGuard.decide(300,2200,1000,true,true,false)==HandoffGuard.Action.RESYNC)
    check(HandoffGuard.decide(300,2200,1000,true,true,true)==HandoffGuard.Action.WAIT)
    check(HandoffGuard.decide(300,2200,1800,true,true,true)==HandoffGuard.Action.CUT_FORWARD)
    check(HandoffGuard.decide(2200,300,1800,true,true,true)==HandoffGuard.Action.CUT)
    for (elapsed in listOf(0L,25L,349L,350L,1799L)) {
        check(HandoffGuard.decide(800,800,elapsed,true,false,false)==HandoffGuard.Action.CUT)
        check(HandoffGuard.decide(800,1200,elapsed,true,false,false)==HandoffGuard.Action.CUT_FORWARD)
        check(HandoffGuard.decide(800,800,elapsed,false,true,false)==HandoffGuard.Action.WAIT)
    }
    val rng=kotlin.random.Random(42)
    repeat(50000){
        val p=rng.nextLong(0,900001);val v=rng.nextLong(0,900001);val t=rng.nextLong(0,2501);val primaryPlaying=rng.nextBoolean();val previewPlaying=rng.nextBoolean();val used=rng.nextBoolean()
        val cut=t>=1800||(primaryPlaying&&!previewPlaying)
        val a=HandoffGuard.decide(p,v,t,primaryPlaying,previewPlaying,used)
        when(a){
            HandoffGuard.Action.BLEND->check(primaryPlaying&&previewPlaying&&kotlin.math.abs(p-v)<=150&&t<1800)
            HandoffGuard.Action.RESYNC->check(primaryPlaying&&previewPlaying&&!used&&v-p>150&&t in 350..1799)
            HandoffGuard.Action.CUT_FORWARD->check(v-p>150&&cut)
            HandoffGuard.Action.CUT->check(cut&&v-p<=150)
            HandoffGuard.Action.WAIT->check(!cut)
        }
    }
    val heard=HeardIntro()
    heard.note("a","b",1300,0f,true);check(heard.take("a","b",0)==null)
    heard.note("a","b",1300,.3f,false);check(heard.take("a","b",0)==null)
    heard.note("a","b",1300,.3f,true);heard.note("a","b",1200,.8f,true)
    check(heard.take("a","b",0)==1300L)
    check(heard.take("a","b",0)==null)
    heard.note("a","b",1300,.3f,true);check(heard.take("a","c",0)==null)
    heard.note("a","b",1300,.3f,true);check(heard.take("a","b",1400)==null)
    heard.note("a","b",1300,.3f,true);heard.clear();check(heard.take("a","b",0)==null)
    repeat(20000){
        val floor=rng.nextLong(1,5000);val current=rng.nextLong(0,6000)
        heard.note("out","next",floor,.5f,true)
        check(heard.take("out","next",current)==floor.takeIf{it>current+40})
    }
    println("PASS: 20000 audible intro floor cases; no backward seek and no stale queue or explicit seek carryover")
    println("PASS: reproduced old unaligned blend; 50000 handoff cases, no backward corrective seek")
}
