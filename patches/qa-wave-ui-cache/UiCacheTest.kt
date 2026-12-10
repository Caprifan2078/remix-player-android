package app.remix.player

import android.content.*
import java.nio.file.Files
import java.util.concurrent.FutureTask

object Player {const val STATE_BUFFERING=2;const val STATE_READY=3}
object MixerSession {var active=false}
class Track(val uri:String)
class Controller(var currentMediaItem:MediaItem?){var playbackState=Player.STATE_READY;var playWhenReady=false;var isPlaying=false}
class MediaItem(val mediaId:String)
class WaveSeekBar {
    var peaks:FloatArray?=null;private set
    fun setWaveform(value:FloatArray?){peaks=value}
    fun setWaveformPreview(value:FloatArray,ready:Int){peaks=value}
}
class TestExecutor {
    val queue=java.util.ArrayDeque<FutureTask<Unit>>()
    var worker=false;private set
    fun submit(task:()->Unit)=FutureTask<Unit>{task()}.also{queue.add(it)}
    fun drain(){worker=true;try{while(queue.isNotEmpty())queue.removeFirst().run()}finally{worker=false}}
}

fun main(){
    val dir=Files.createTempDirectory("wave-ui-cache").toFile()
    try{
        val r=Resolver();val ctx=Context(dir,r);val a=ActualWaveUi(ctx)
        WaveReader.reads=0
        r.onQuery={check(a.isWorker()){"Provider queried on UI thread"}}
        fun show(expected:Float){a.open();a.drain();check(a.peaks()?.all{it==expected}==true){"Expected $expected, got ${a.peaks()?.firstOrNull()}"}}
        show(.1f);check(WaveReader.reads==1)
        repeat(64){a.tick()};a.drain();check(WaveReader.reads==1)
        a.close();check(a.peaks()==null);r.modified=2
        show(.2f);check(WaveReader.reads==2)
        a.close();show(.2f);check(WaveReader.reads==2)
        a.close();r.modified=0;show(.1f);check(WaveReader.reads==3)
        a.close();show(.1f);check(WaveReader.reads==4)
        a.close();r.modified=3;a.open();a.close();a.drain();check(a.peaks()==null);check(WaveReader.reads==4)
        show(.3f);check(WaveReader.reads==5)
        a.close();r.modified=4;a.open();a.tick();a.drain();check(a.peaks()?.firstOrNull()==.4f);check(WaveReader.reads==6)
        // Run both queued and already-displayed previews, with a completed, partial or failed decode.
        for(displayed in listOf(false,true))for(mode in 0..2){
            a.close();r.modified=100+mode.toLong()+if(displayed)10 else 0
            WaveReader.emitPreview=true;WaveReader.incomplete=mode==1;WaveReader.fail=mode==2
            WaveReader.onRead={
                if(displayed){a.drainUi();check(a.peaks()!=null){"Preview must be visible before replacement"}}
                r.modified+=50
            }
            a.open();a.drain()
            check(a.peaks()==null){"Stale preview after replacement: displayed=$displayed mode=$mode"}
        }
        // A genuine incomplete read with unchanged identity must retain its useful preview.
        a.close();r.modified=300;WaveReader.onRead=null;WaveReader.fail=false;WaveReader.incomplete=true
        a.open();a.drain();check(a.peaks()?.firstOrNull()==.9f){"Unchanged partial waveform discarded"}
        a.close();r.modified=301;WaveReader.incomplete=false;WaveReader.fail=false;WaveReader.emitPreview=false
        show(.9f)
        println("PASS: six stale preview order/outcome combinations; unchanged partial and fresh recovery controls")
        println("PASS: same URI replacement, validated disk reuse, missing metadata, 64 idle ticks, cancel/reopen, queued work and worker-only metadata")
        // AI work permits only cached waveforms; defer cache misses until idle.
        val previous=WaveReader.reads
        a.close();a.busy(true);a.open();a.drain();check(a.peaks()?.firstOrNull()==.9f&&WaveReader.reads==previous)
        a.song("content://test/other");a.drain();check(a.peaks()==null&&WaveReader.reads==previous)
        repeat(64){a.tick();a.drain()};check(WaveReader.reads==previous)
        a.busy(false);a.drain();check(a.peaks()?.firstOrNull()==.9f&&WaveReader.reads==previous+1)
        println("PASS: busy cache hit, miss, idle ticks, deferred decode")
    }finally{dir.deleteRecursively()}
}
