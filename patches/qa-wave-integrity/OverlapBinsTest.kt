package app.remix.player
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.roundToLong

fun main(){
    var cases=0
    for(rate in listOf(8000,16000,44100,48000,96000,192000))for(channels in listOf(1,2,6,8))for(floating in listOf(false,true)){
        fun feed(b:WaveBins,start:Int,count:Int,high:Boolean=false){
            val buf=ByteBuffer.allocate(count*channels*(if(floating)4 else 2)).order(ByteOrder.nativeOrder())
            repeat(count*channels){if(floating)buf.putFloat(if(high).875f else .125f)else buf.putShort(if(high)28672 else 4096)}
            buf.flip();b.add(buf,channels,floating,(start*1e6/rate).roundToLong());check(!buf.hasRemaining())
        }
        val clean=WaveBins(1_000_000,rate,16)
        feed(clean,0,rate/2);feed(clean,rate/2,rate-rate/2)
        check(clean.finish()!!.all{it==.125f})
        for(overlap in listOf(1,rate/16,rate/4)){
            val b=WaveBins(1_000_000,rate,16)
            feed(b,0,rate/2);feed(b,rate/2-overlap,overlap,true);feed(b,rate/2,rate-rate/2)
            check(b.finish()==null){"Overlapping conflicting timestamps certified a complete waveform: rate=$rate channels=$channels float=$floating overlap=$overlap"}
            val preview=b.preview()!!.first
            val first=(rate/2-overlap)*16/rate
            for(i in 0 until 16){if(i in first..7)check(preview[i].isNaN())else check(preview[i]==.125f)}
            cases++
        }
        // Partial overlap followed by new frames must also remain untrusted.
        val partial=WaveBins(1_000_000,rate,16)
        feed(partial,0,rate/2);feed(partial,rate/4,rate-rate/4)
        check(partial.finish()==null)
        check(partial.preview()!!.first.withIndex().all{(i,x)->if(i in 4..7)x.isNaN() else x==.125f})
        cases++
    }
    println("PASS: $cases overlap cases, 48 complete controls, exact unaffected bins")
}
