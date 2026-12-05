package app.remix.player
import java.nio.*
import kotlin.math.*
fun main(){
    val rng=kotlin.random.Random(42)
    repeat(500){case->
        val rate=listOf(8000,16000,44100,48000,96000)[case%5];val seconds=1+case%3;val total=rate*seconds;val channels=1+case%2;val floating=case%3==0
        val bins=16+case%145;val collector=WaveBins(seconds*1000000L,rate,bins);val expected=FloatArray(bins);var frame=0
        while(frame<total){val n=minOf(total-frame,1+rng.nextInt(4096));val b=ByteBuffer.allocate(n*channels*(if(floating)4 else 2)).order(ByteOrder.LITTLE_ENDIAN)
            repeat(n){f->repeat(channels){val v=if(floating){val x=rng.nextFloat()*2-1;b.putFloat(x);abs(x)}else{val x=rng.nextInt(-32768,32768);b.putShort(x.toShort());abs(x)/32768f};val k=(frame+f)*bins/total;expected[k]=maxOf(expected[k],v)}}
            b.flip();collector.add(b,channels,floating,(frame*1000000.0/rate).roundToLong());frame+=n
        };check(collector.finish()!!.contentEquals(expected)){"case $case"}
    }
    check(WaveBins(1_000_000,8000).finish()==null)
    val b=ByteBuffer.allocate(16000).order(ByteOrder.LITTLE_ENDIAN);repeat(8000){b.putShort(if(it==0)Short.MIN_VALUE else 0)};b.flip();val wave=WaveBins(1_000_000,8000);wave.add(b,1,false,0);check(wave.finish()!![0]==1f);check(wave.finish()!!.drop(1).all{it==0f})
    // Format changes preserve exact finite peaks; corrupt bins must never certify a complete cache.
    for(corrupt in listOf(false,true)){
        val mixed=WaveBins(1_000_000,8000,16)
        val floats=ByteBuffer.allocate(4000*4).order(ByteOrder.LITTLE_ENDIAN)
        repeat(4000){floats.putFloat(when(it%5){0->if(corrupt)Float.NaN else 0f;1->if(corrupt)Float.POSITIVE_INFINITY else 0f;2->-.6f;else->0f})}
        floats.flip();mixed.add(floats,1,true,0)
        val shorts=ByteBuffer.allocate(4000*2).order(ByteOrder.LITTLE_ENDIAN)
        repeat(4000){shorts.putShort((-16384).toShort())};shorts.flip();mixed.add(shorts,1,false,500_000)
        if(corrupt){
            check(mixed.finish()==null)
            val (partial,last)=mixed.preview()!!
            check(last==16&&partial.take(8).all{it.isNaN()}&&partial.drop(8).all{it==.5f})
        }else check(mixed.finish()!!.contentEquals(FloatArray(16){if(it<8).6f else .5f}))
    }
    // Exercise direct codec-like buffers, all supported channel counts, both byte orders,
    // positions/limits and exact byte consumption across 8192-sample cancellation chunks.
    for(channels in 1..8)for(floating in listOf(false,true))for(order in listOf(ByteOrder.LITTLE_ENDIAN,ByteOrder.BIG_ENDIAN)){
        val frames=16000;val bytes=if(floating)4 else 2;val offset=16
        val buf=ByteBuffer.allocateDirect(offset+frames*channels*bytes+8).order(order)
        buf.position(offset);val expected=FloatArray(160)
        repeat(frames){f->repeat(channels){c->
            val raw=((f*103+c*31)%65536)-32768
            val value=if(floating){val x=raw/32768f;buf.putFloat(x);abs(x)}else{buf.putShort(raw.toShort());abs(raw)/32768f}
            val k=f*160/frames;expected[k]=maxOf(expected[k],value)
        }}
        val end=buf.position();buf.limit(end);buf.position(offset)
        val collector=WaveBins(2_000_000L,8000)
        collector.add(buf,channels,floating,0)
        check(buf.position()==end)
        check(collector.finish()!!.contentEquals(expected)){"direct $channels $floating $order"}
    }
    val gate=WaveDecodeGate()
    check(!gate.allow("a",false,true,false,1000))
    check(!gate.allow("a",true,true,false,1100))
    check(!gate.allow("a",true,true,true,1200))
    check(!gate.allow("a",true,true,true,1449))
    check(gate.allow("a",true,true,true,1450))
    check(!gate.allow("b",true,true,true,1451))
    check(!gate.allow("b",false,true,false,2000))
    check(!gate.allow("b",true,true,true,2100))
    check(gate.allow("b",true,true,true,2350))
    check(gate.allow("b",true,false,false,2351))
    gate.reset()
    check(!gate.allow("b",true,true,true,2352))
    println("PASS: 32 direct-buffer format combinations, exact peak identity and playback-first gate")
    println("PASS: 500 randomized waveforms exact against per-frame reference, five rates, mono/stereo, float/PCM16, irregular chunks, silence and incomplete input")
}
