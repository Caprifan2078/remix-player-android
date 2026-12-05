package app.remix.player

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.abs
import kotlin.math.sin

// Stub only Media3's buffer plumbing; audio processor and EQ are actual generated source.
annotation class UnstableApi
object C {const val ENCODING_PCM_16BIT=2}
object AudioProcessor {data class AudioFormat(val sampleRate:Int,val channelCount:Int,val encoding:Int){companion object{val NOT_SET=AudioFormat(-1,-1,-1)}}}
abstract class BaseAudioProcessor {
    protected var inputAudioFormat=AudioProcessor.AudioFormat.NOT_SET
    private var output=ByteBuffer.allocate(0)
    fun configure(f:AudioProcessor.AudioFormat){inputAudioFormat=f;onConfigure(f)}
    fun flush(){output=ByteBuffer.allocate(0);onFlush()}
    protected fun replaceOutputBuffer(n:Int):ByteBuffer=ByteBuffer.allocate(n).also{output=it}
    fun getOutput()=output.also{output=ByteBuffer.allocate(0)}
    abstract fun onConfigure(inputAudioFormat:AudioProcessor.AudioFormat):AudioProcessor.AudioFormat
    abstract fun onFlush()
    abstract fun queueInput(inputBuffer:ByteBuffer)
}
fun main(){
    val flat=List(10){0f};val boosted=List(10){12f};val cut=List(10){-12f}
    var cases=0;var largest=0
    for(rate in listOf(8000,22050,44100,48000,96000,192000))for(channels in listOf(1,2,6)){
        val p=RemixProcessor();Presets.active=Presets.all.first();EqualizerSettings.set(flat)
        p.configure(AudioProcessor.AudioFormat(rate,channels,C.ENCODING_PCM_16BIT));p.flush()
        fun block(n:Int,signal:(Int,Int)->Short={_,c->if(c%2==0)12000 else -6000}):ShortArray{
            val b=ByteBuffer.allocate(n*channels*2).order(ByteOrder.nativeOrder())
            repeat(n){i->repeat(channels){c->b.putShort(signal(i,c))}}
            b.flip();p.queueInput(b);check(!b.hasRemaining());val out=p.getOutput().order(ByteOrder.nativeOrder());check(out.remaining()==n*channels*2)
            return ShortArray(n*channels){out.short}
        }
        val dry=block(64);EqualizerSettings.set(boosted)
        val first=block(1);check(first.contentEquals(dry.takeLast(channels).toShortArray())){"EQ activation discontinuity: rate=$rate channels=$channels dry=${dry.last()} switched=${first.last()}"}
        EqualizerSettings.set(cut);val next=block(1);largest=maxOf(largest,abs(first[0].toInt()-next[0].toInt()));check(abs(first[0].toInt()-next[0].toInt())<500)
        block(rate/100);block(rate/100+1);EqualizerSettings.set(flat);block(rate/100+1)
        val identity=block(256){i,c->(32767*sin(i*.78+c)).toInt().toShort()}
        check(identity.withIndex().all{(i,v)->v==(32767*sin((i/channels)*.78+i%channels)).toInt().toShort()})
        // Rapid changes, different buffer boundaries, high-amplitude multichannel signal.
        repeat(300){i->EqualizerSettings.set(when(i%3){0->boosted;1->cut;else->flat});val n=1+i%97;block(n){j,c->(32000*sin(j*.19+c)).toInt().toShort()};cases++}
        EqualizerSettings.set(flat);repeat(3){block(rate/100+1)}
        check(block(8).withIndex().all{(i,v)->v.toInt()==if((i%channels)%2==0)12000 else -6000})
    }
    println("PASS: $cases rapid edits, 18 rate/channel combinations, dry PCM identity, coalescing and endpoint continuity; largest second-frame step=$largest PCM units")
}
