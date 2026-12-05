package app.remix.player

import java.io.ByteArrayInputStream
import java.io.RandomAccessFile
import kotlin.math.sqrt

/** Per-operation PCM scratch, no shared mutable buffer between jobs. Preserve the
 * exact previous downmix, resampling, mean, variance and float normalization. */
internal class CtcPcmInput {
    private var scratch=ByteArray(0)
    fun prepare(pcm:RandomAccessFile,startFrame:Long,endFrame:Long):FloatArray?{
        require(startFrame>=0&&endFrame>=startFrame&&endFrame-startFrame<=20L*44100)
        require(endFrame<=pcm.length()/4&&pcm.length()%4==0L)
        if(Thread.currentThread().isInterrupted)throw InterruptedException()
        val frames=endFrame-startFrame
        val samples=((frames*16000+44100-1)/44100).toInt()
        if(samples<400)return null
        val bytes=(frames*4).toInt()
        if(scratch.size<bytes)scratch=ByteArray(bytes)
        pcm.seek(startFrame*4);pcm.readFully(scratch,0,bytes)
        val values=FloatArray(samples);var size=0
        SubtitleCore.mono16k(ByteArrayInputStream(scratch,0,bytes),adaptive=true){sample->
            check(size<samples){"Unexpected PCM sample count"}
            values[size++]=sample/32768f
        }
        check(size==samples){"Incomplete PCM resampling"}
        val mean=values.average();val variance=values.sumOf{(it-mean)*(it-mean)}/size
        if(variance<1e-8)return null
        val divisor=sqrt(variance+1e-7)
        for(j in values.indices){
            if(j%8192==0&&Thread.currentThread().isInterrupted)throw InterruptedException()
            values[j]=((values[j]-mean)/divisor).toFloat()
        }
        return values
    }
}
