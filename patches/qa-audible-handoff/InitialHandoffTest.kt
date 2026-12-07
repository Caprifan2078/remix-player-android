package app.remix.player

class Player {companion object{const val STATE_READY=3}}
class SystemClock {companion object{fun elapsedRealtime()=1234L}}
class FakePreview(var currentPosition:Long,var duration:Long=14000L,var volume:Float=.8f,var isPlaying:Boolean=true,var playbackState:Int=Player.STATE_READY)
class FakeMain {var currentMediaItemIndex=0;var currentPosition=0L;var volume=1f;var seek:Pair<Int,Long>?=null;fun seekTo(index:Int,target:Long){seek=index to target}}
fun main(){
    fun checkCase(pos:Long,heard:Long?,gain:Float=.8f,duration:Long=14000,primaryIndex:Int=0,primaryPosition:Long=0,expected:Long?){
        val p=FakePreview(pos,duration,gain);val a=ActualHandoff(p)
        a.main.currentMediaItemIndex=primaryIndex
        a.main.currentPosition=primaryPosition
        if(heard!=null)a.note(heard)
        a.run()
        if(expected==null){check(a.aborted){"Unheard or unverifiable intro promoted at $pos; heard=$heard; gain=$gain; seek=${a.main.seek}"};check(a.main.seek==null);check(a.main.volume==1f);check(!a.handing);check(p.volume.toBits()==gain.toBits()||p.volume==0f)}
        else{check(!a.aborted&&a.handing);check(a.main.seek==1 to expected);check(a.main.volume==0f&&p.volume==1f)}
    }
    checkCase(2000,null,0f,expected=null)
    checkCase(2000,null,expected=null)
    checkCase(2000,1000,expected=null)
    checkCase(2000,1990,0f,expected=null)
    checkCase(2000,2000,expected=2000)
    checkCase(2000,1900,expected=1900)
    checkCase(2000,1990,duration=0,expected=null)
    checkCase(14000,14000,duration=14000,expected=null)
    checkCase(40,40,expected=null)
    checkCase(2000,2000,Float.NaN,expected=null)
    checkCase(800,800,primaryIndex=1,primaryPosition=1200,expected=null)
    checkCase(800,800,primaryIndex=1,primaryPosition=800,expected=null)
    checkCase(800,800,primaryIndex=1,primaryPosition=760,expected=null)
    checkCase(800,800,primaryIndex=1,primaryPosition=759,expected=800)
    checkCase(800,800,primaryIndex=0,primaryPosition=1200,expected=800)
    val random=kotlin.random.Random(20261205)
    repeat(20000){
        val pos=random.nextLong(0,14000);val heard=random.nextLong(0,14000);val gain=random.nextFloat()
        val observed=minOf(pos,heard)
        val primaryIndex=random.nextInt(2)
        val primaryPosition=random.nextLong(0,14000)
        val start=if(primaryIndex==1)primaryPosition else 0L
        val expected=observed.takeIf{it>start+40&&pos-it<=150&&gain>.05f}
        checkCase(pos,heard,gain,primaryIndex=primaryIndex,primaryPosition=primaryPosition,expected=expected)
    }
    println("PASS: 15 targeted and 20000 randomized actual initial-handoff cases; only audible observed positions can be promoted")
}
