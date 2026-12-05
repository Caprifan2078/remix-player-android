package app.remix.player

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.*
import kotlin.random.Random

fun main(){
    val core=ReplayGainCore
    val track="REPLAYGAIN_TRACK_GAIN";val peak="REPLAYGAIN_TRACK_PEAK"
    val tags=core.parse(listOf(track to "+6.0206 dB",peak to "0.25","REPLAYGAIN_ALBUM_GAIN" to "-6.0206 dB","REPLAYGAIN_ALBUM_PEAK" to "0.9"))
    check(abs(core.multiplier(tags,ReplayGainCore.Mode.TRACK)!!-2.0)<1e-6)
    check(abs(core.multiplier(tags,ReplayGainCore.Mode.ALBUM)!!-.5)<1e-6)
    check(core.multiplier(tags,ReplayGainCore.Mode.OFF)==null)
    check(core.multiplier(ReplayGainCore.Tags(),ReplayGainCore.Mode.TRACK)==null)
    check(core.multiplier(tags.copy(trackPeak=null),ReplayGainCore.Mode.TRACK)==core.ceiling)
    check(core.multiplier(tags.copy(trackGain=null),ReplayGainCore.Mode.TRACK)==core.multiplier(tags,ReplayGainCore.Mode.ALBUM))
    check(core.parse(listOf(track to "-5",track.lowercase() to "-5.0")).trackGain==-5.0)
    check(core.parse(listOf(track to "-5",track to "-4",track to "-5")).trackGain==null)
    for(v in listOf("NaN","Infinity","1e9","3,5 dB","+99 dB","--1","5 dB junk","1".repeat(65)))check(core.parse(listOf(track to v,track to "-5")).trackGain==null)
    check(core.parse(List(4097){track to "-5"})==ReplayGainCore.Tags())
    check(core.mode("BROKEN")==ReplayGainCore.Mode.OFF)
    val random=Random(135);repeat(100000){
        val gain=random.nextDouble(-60.0,30.0);val p=random.nextDouble(.00001,16.0)
        val factor=core.multiplier(ReplayGainCore.Tags(gain,p),ReplayGainCore.Mode.TRACK)!!
        check(factor.isFinite()&&factor>0&&factor*p<=core.ceiling+1e-12&&factor<=10.0.pow(gain/20))
    }
    fun write(b:ByteBuffer,n:Int,p:ReplayGainCore.Pcm){when(p){
        ReplayGainCore.Pcm.S16->b.putShort(n.toShort())
        ReplayGainCore.Pcm.S24->{b.put(n.toByte());b.put((n shr 8).toByte());b.put((n shr 16).toByte())}
        ReplayGainCore.Pcm.S32->b.putInt(n)
        ReplayGainCore.Pcm.F32->b.putFloat(n/2147483648f)
    }}
    fun read(b:ByteBuffer,i:Int,p:ReplayGainCore.Pcm):Double=when(p){
        ReplayGainCore.Pcm.S16->b.getShort(i)/p.scale
        ReplayGainCore.Pcm.S24->((b.get(i).toInt() and 255) or ((b.get(i+1).toInt() and 255) shl 8) or (b.get(i+2).toInt() shl 16))/p.scale
        ReplayGainCore.Pcm.S32->b.getInt(i)/p.scale
        ReplayGainCore.Pcm.F32->b.getFloat(i).toDouble()
    }
    val staging=ReplayGainCore.Buffer();var calls=0;var samples=0L
    repeat(5000){case->
        val p=ReplayGainCore.Pcm.entries[case%4];val ch=listOf(1,2,6,8)[case/4%4];val count=random.nextInt(1,65)*ch
        val prefix=random.nextInt(0,7);val n=prefix+count*p.bytes
        val data=ByteBuffer.allocateDirect(n).order(ByteOrder.LITTLE_ENDIAN);repeat(prefix){data.put(42)}
        repeat(count){write(data,when(p){ReplayGainCore.Pcm.S16->random.nextInt(-32768,32768);ReplayGainCore.Pcm.S24->random.nextInt(-8388608,8388608);else->random.nextInt()},p)}
        data.flip();data.position(prefix)
        val input=data.asReadOnlyBuffer().order(ByteOrder.LITTLE_ENDIAN)
        val saved=ByteArray(n);data.duplicate().apply{position(0)}.get(saved)
        val source=DoubleArray(count){read(data,prefix+it*p.bytes,p)}
        val requested=if(case%7==0)null else random.nextDouble(.01,5.0)
        val safe=requested?.let{minOf(it,core.ceiling/(source.maxOf{v->abs(v)}.coerceAtLeast(1e-15)))}
        val output=ByteBuffer.allocate(count*p.bytes).order(ByteOrder.LITTLE_ENDIAN)
        var first:ByteBuffer?=null;var readBytes=0
        do{
            val done=staging.handle(input,if(first==null)requested else 10.0,p,ch){b->
                if(first==null)first=b else check(first===b)
                if(requested==null)check(b===input)else check(b!==input)
                val k=minOf(b.remaining(),random.nextInt(1,13)*p.bytes)
                repeat(k){output.put(b.get())};readBytes+=k;calls++
                !b.hasRemaining()
            }
            check(input.position()==prefix+readBytes)
        }while(!done)
        check(output.position()==count*p.bytes);output.flip()
        for(i in 0 until count){
            val actual=read(output,i*p.bytes,p);val expected=source[i]*(safe?:1.0)
            val tolerance=if(p==ReplayGainCore.Pcm.F32)1e-7 else 1.0/p.scale
            check(abs(actual-expected)<=tolerance){"case=$case sample=$i actual=$actual expected=$expected"}
            if(safe!=null)check(abs(actual)<=core.ceiling+tolerance);samples++
        }
        val after=ByteArray(n);data.duplicate().apply{position(0)}.get(after);check(saved.contentEquals(after))
    }
    val test=ByteBuffer.allocateDirect(4).order(ByteOrder.LITTLE_ENDIAN).putShort(10000).putShort(-10000).apply{flip()}
    staging.handle(test,.5,ReplayGainCore.Pcm.S16,1){b->check(b.short.toInt()==5000);false};staging.clear()
    val next=ByteBuffer.allocateDirect(2).order(ByteOrder.LITTLE_ENDIAN).putShort(10000).apply{flip()}
    check(staging.handle(next,null,ReplayGainCore.Pcm.S16,1){b->check(b===next&&b.short.toInt()==10000);true})
    val float=ByteBuffer.allocateDirect(12).order(ByteOrder.LITTLE_ENDIAN).putFloat(Float.NaN).putFloat(Float.POSITIVE_INFINITY).putFloat(.8f).apply{flip()}
    check(staging.handle(float,10.0,ReplayGainCore.Pcm.F32,1){b->check(b.float==0f&&b.float==0f&&b.float<=core.ceiling.toFloat());true})
    println("PASS: 100000 metadata peak-bound checks; 5000 randomized PCM chunks, $samples samples, $calls partial writes, OFF identity, cancellation, invalid float PCM")
}
