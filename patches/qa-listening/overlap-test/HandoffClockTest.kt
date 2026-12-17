package app.remix.player
import android.content.Context
import android.os.SystemClock
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackParameters
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer

private data class Fixture(val live:LiveOverlap,val main:ExoPlayer,val preview:ExoPlayer)
private fun setup():Fixture{
    val main=ExoPlayer().apply{items=listOf(MediaItem("A"),MediaItem("B"));currentPosition=15000;seekBuffers=true}
    val live=LiveOverlap(Context(),main)
    SystemClock.now=10000;SystemClock.step=0
    check(live.tick(5000,true))
    val preview=ExoPlayer.lastBuilt!!
    main.currentPosition=18500;preview.currentPosition=3500;SystemClock.now=13500;check(live.tick(5000,true));check(preview.volume>.05f)
    main.currentPosition=19600;preview.currentPosition=4600;SystemClock.now=14600;check(live.tick(5000,true))
    main.autoTransition();preview.currentPosition=4750
    check(main.volume==0f)
    return Fixture(live,main,preview)
}
private fun automaticHandoff(clockStep:Long,bufferDelay:Long,drift:Long){
    val(live,main,preview)=setup()
    SystemClock.now=14750;SystemClock.step=clockStep
    check(live.tick(5000,true)){"Clock advanced during automatic handoff, second decoder released prematurely: ${preview.released}; seeks=${main.seeks}"}
    check(!preview.released&&preview.isPlaying&&preview.volume==1f&&main.volume==0f&&main.playbackState==Player.STATE_BUFFERING)
    check(main.seeks==listOf(1 to 4750L))
    SystemClock.step=0
    val begin=14750+bufferDelay+clockStep*2
    SystemClock.now=begin;main.playbackState=Player.STATE_READY;main.isPlaying=true;main.currentPosition=4750+bufferDelay;preview.currentPosition=4750+bufferDelay+drift
    check(live.tick(5000,true))
    // Rate v3: when the preview is ahead by 5..150 ms, the muted primary gets a temporary
    // speed correction and stays muted until the gap closes, then the 80 ms blend runs.
    // Advance both decoders by their real playback speed instead of assuming fixed positions.
    var mainMs=0.0;var previewMs=0.0;var t=0L
    while(t<1800L&&!preview.released){
        t++
        mainMs+=main.playbackParameters.speed;previewMs+=1.0
        SystemClock.now=begin+t
        main.currentPosition=4750L+bufferDelay+mainMs.toLong()
        preview.currentPosition=4750L+bufferDelay+drift+previewMs.toLong()
        val active=live.tick(5000,true)
        if(main.playbackParameters.speed!=1f)check(!preview.released&&preview.volume==1f&&main.volume==0f&&main.playbackParameters.speed<=1.21f&&active)
    }
    check(preview.released&&main.volume==1f){"No blend completion at drift=$drift delay=$bufferDelay t=$t"}
    check(main.seeks==listOf(1 to 4750L)){"Successful blend triggered an extra seek and buffering at drift=$drift: ${main.seeks}"}
    check(main.playbackState==Player.STATE_READY&&main.isPlaying)
    check(main.playbackParameters==PlaybackParameters.DEFAULT)
    live.close()
}
fun main(){
    automaticHandoff(1,100,0)
    automaticHandoff(1,100,60)
    var cases=0
    for(step in 0L..10L)for(delay in listOf(25L,100L,300L,500L,1000L,1500L))for(drift in listOf(-150L,-80L,-40L,0L,40L,60L,100L,150L)){
        automaticHandoff(step,delay,drift);cases++
    }
    var nearDeadline=0
    for(step in 0L..10L)for(delay in listOf(1700L,1720L,1750L,1770L,1790L))for(drift in listOf(-150L,-80L,-40L,0L,40L,60L,100L,150L)){
        if(delay+step*2>=1800)continue
        automaticHandoff(step,delay,drift);nearDeadline++
    }
    println("PASS $nearDeadline late aligned blend combinations")
    var guardCases=0
    for(elapsed in listOf(1799L,1800L,1801L,1880L,2500L))for(drift in -300L..300L)for(a in listOf(false,true))for(b in listOf(false,true))for(active in listOf(false,true)){
        val ordinary=HandoffGuard.decide(5000,5000+drift,elapsed,a,b,false)
        val got=HandoffGuard.decide(5000,5000+drift,elapsed,a,b,false,active)
        val expected=if(active&&a&&b&&kotlin.math.abs(drift)<=150)HandoffGuard.Action.BLEND else ordinary
        check(got==expected);guardCases++
    }
    for(t in listOf(-1L,0L,1800L)){
        check(HandoffGuard.decide(-1,5000,t,true,true,false,true)==HandoffGuard.Action.CUT)
        check(HandoffGuard.decide(5000,-1,t,true,true,false,true)==HandoffGuard.Action.CUT)
    }
    check(HandoffGuard.decide(5000,5000,-1,true,true,false,true)==HandoffGuard.Action.CUT)
    println("PASS $guardCases deadline guard combinations; invalid times rejected")
    // Loss of readiness/alignment must still end an in-progress blend at the deadline.
    for(mode in 0..3){
        val(live,main,preview)=setup();SystemClock.now=14750;check(live.tick(5000,true))
        SystemClock.now=16500;main.playbackState=Player.STATE_READY;main.isPlaying=true;main.currentPosition=6500;preview.currentPosition=6560;check(live.tick(5000,true))
        SystemClock.now=16550
        when(mode){0->{preview.playbackState=Player.STATE_ENDED;preview.isPlaying=false};1->preview.playerError=IllegalStateException("decoder");2->main.isPlaying=false;3->preview.currentPosition=6900}
        check(!live.tick(5000,true));check(preview.released&&main.volume==1f)
    }
    println("PASS 4 late-blend failure paths")
    // The fallback still restores primary gain if the preview fails.
    run{val(live,main,preview)=setup();SystemClock.now=14750;SystemClock.step=1;check(live.tick(5000,true));preview.playbackState=Player.STATE_ENDED;preview.isPlaying=false;main.playbackState=Player.STATE_READY;main.isPlaying=true;SystemClock.now=14850;check(!live.tick(5000,true));check(preview.released&&main.volume==1f)}
    // User seek invalidates intro ownership; it must not be re-applied.
    run{val(live,main,preview)=setup();SystemClock.now=14750;SystemClock.step=1;check(live.tick(5000,true));main.seekTo(1,500);check(preview.released&&main.volume==1f);check(main.seeks.last()==1 to 500L)}
    println("PASS $cases clock/delay/drift combinations; fallback and explicit seek")
}
