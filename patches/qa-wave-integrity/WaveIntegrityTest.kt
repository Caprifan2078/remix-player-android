package app.remix.player

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.abs
import kotlin.random.Random

fun main(){
    fun decoded(values:FloatArray,rate:Int,channels:Int):WaveBins{
        val bins=WaveBins(1_000_000L,rate)
        val buffer=ByteBuffer.allocateDirect(values.size*4).order(ByteOrder.nativeOrder())
        values.forEach{buffer.putFloat(it)};buffer.flip()
        bins.add(buffer,channels,true,0L)
        check(!buffer.hasRemaining())
        return bins
    }
    val rng=Random(130)
    var clean=0;var damaged=0
    for(rate in listOf(8000,16000,44100,48000,96000))for(channels in listOf(1,2,6,8)){
        val signal=FloatArray(rate*channels){rng.nextFloat()*2f-1f}
        val expected=FloatArray(160)
        for(i in signal.indices){val bin=(i/channels*160L/rate).toInt();expected[bin]=maxOf(expected[bin],abs(signal[i]))}
        check(decoded(signal,rate,channels).finish()!!.contentEquals(expected));clean++
        // One non-finite value in a complete decoder buffer must not become a trusted peak.
        for(bad in listOf(Float.NaN,Float.POSITIVE_INFINITY,Float.NEGATIVE_INFINITY))for(bin in listOf(0,79,159)){
            val pos=((bin.toLong()*rate+159)/160).toInt()*channels+channels-1
            val saved=signal[pos];signal[pos]=bad
            val wave=decoded(signal,rate,channels)
            check(wave.finish()==null){"Invalid sample was accepted as exact: $rate Hz, $channels channels, bin $bin, $bad"}
            val (partial,last)=wave.preview()!!
            check(partial[bin].isNaN());check(last==if(bin==159)159 else 160)
            for(i in expected.indices)if(i!=bin)check(partial[i].toBits()==expected[i].toBits())
            signal[pos]=saved;damaged++
        }
    }
    // The full-scale positive finite decoder value is still clamped, not treated as missing.
    check(decoded(FloatArray(8000){1.25f},8000,1).finish()!!.all{it==1f})
    for(p in AppPalette.all){
        check(AppPalette.contrast(p.accent,p.bg)>=4.5)
        check(AppPalette.contrast(p.future,p.bg)>=3.0)
        check(AppPalette.contrast(p.accent,p.surface)>=3.0)
        check(AppPalette.contrast(p.future,p.surface)>=3.0)
    }
    println("PASS: $clean exact clean PCM controls, $damaged corrupted sample cases, 1 finite clipping case, 20 theme contrast checks")
}
