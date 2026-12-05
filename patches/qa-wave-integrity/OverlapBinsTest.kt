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
        // Identical recent peaks remain valid; an older overlap outside bounded history does not.
        val partial=WaveBins(1_000_000,rate,16)
        feed(partial,0,rate/2);feed(partial,rate/4,rate-rate/4)
        val unknownUntil=(rate/2-8192).coerceAtLeast(rate/4)
        check((partial.finish()!=null)==(unknownUntil==rate/4))
        val expectedUnknown=(4..7).filter{i->i.toLong()*rate/16<unknownUntil&&unknownUntil>rate/4}
        check(partial.preview()!!.first.withIndex().all{(i,x)->if(i in expectedUnknown)x.isNaN() else x==.125f})
        // A lower conflicting peak must not silently overwrite an earlier observation.
        val lower=WaveBins(1_000_000,rate,16)
        feed(lower,0,rate/2,true);feed(lower,rate/2-1,1);feed(lower,rate/2,rate-rate/2)
        check(lower.finish()==null&&lower.preview()!!.first[7].isNaN())
        cases++
        cases++
    }
    val random=kotlin.random.Random(133)
    repeat(1000){case->
        val rate=8000;val bins=160;val values=ShortArray(rate){random.nextInt(-32768,32768).toShort()}
        val w=WaveBins(1_000_000,rate,bins);val expected=FloatArray(bins);val damaged=BooleanArray(bins)
        for(i in values.indices)expected[i/50]=maxOf(expected[i/50],kotlin.math.abs(values[i].toInt())/32768f)
        var end=0;var prior=0
        while(end<rate){
            val start=if(end==0)0 else maxOf(prior,end-random.nextInt(0,512))
            val next=minOf(rate,end+random.nextInt(1,768))
            val corrupt=if(case%2==1&&start<end)random.nextInt(start,end)else -1
            val b=ByteBuffer.allocate((next-start)*2).order(ByteOrder.nativeOrder())
            for(i in start until next){
                val value=if(i==corrupt){damaged[i/50]=true;if(values[i].toInt()==0)1.toShort()else 0.toShort()}else values[i]
                b.putShort(value)
            }
            b.flip();w.add(b,1,false,start*125L);check(!b.hasRemaining());prior=start;end=next
        }
        val finished=w.finish()
        if(damaged.none{it})check(finished!!.contentEquals(expected))else check(finished==null)
        val preview=w.preview()!!.first
        for(i in expected.indices)if(damaged[i])check(preview[i].isNaN())else check(preview[i]==expected[i])
    }
    println("PASS: 1000 independent per-frame reference cases with monotone overlapping chunks and exact peak conflicts")
    println("PASS: $cases overlap cases, 48 complete controls plus identical overlap and lower-conflict controls, exact unaffected bins")
}
