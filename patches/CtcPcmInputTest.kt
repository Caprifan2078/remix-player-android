package app.remix.player

import java.io.ByteArrayInputStream
import java.io.RandomAccessFile
import java.io.File
import kotlin.math.sqrt
import kotlin.random.Random

fun main(){
    val rng=Random(132)
    val file=File.createTempFile("ctc-test-",".pcm")
    fun old(pcm:RandomAccessFile,start:Long,end:Long):FloatArray?{
        val bytes=ByteArray(((end-start)*4).toInt());pcm.seek(start*4);pcm.readFully(bytes)
        val values=FloatArray((bytes.size/4*16000L/44100+64).toInt());var size=0
        SubtitleCore.mono16k(ByteArrayInputStream(bytes),adaptive=true){sample->if(size<values.size)values[size++]=sample/32768f}
        if(size<400)return null
        val input=values.copyOf(size);val mean=input.average();val variance=input.sumOf{(it-mean)*(it-mean)}/size
        if(variance<1e-8)return null
        for(j in input.indices)input[j]=((input[j]-mean)/sqrt(variance+1e-7)).toFloat()
        return input
    }
    try{
        val count=20*44100
        file.outputStream().buffered().use{out->repeat(count){i->
            val left=if(i<44100)0 else rng.nextInt(-32768,32768)
            val right=when{ i<44100->0; i<5*44100->-left; i<10*44100->left; i<15*44100->0;else->rng.nextInt(-32768,32768)}
            StemCore.writeShort(out,left.toShort());StemCore.writeShort(out,right.toShort())
        }}
        RandomAccessFile(file,"r").use{pcm->
            val prepared=CtcPcmInput()
            fun compare(start:Long,end:Long){
                val a=old(pcm,start,end);val b=prepared.prepare(pcm,start,end)
                check(a?.size==b?.size)
                if(a!=null&&b!=null)check(a.indices.all{a[it].toRawBits()==b[it].toRawBits()}){"PCM differs at $start/$end"}
            }
            for(n in listOf(0L,1L,1000L,1100L,1101L,1102L,1103L,1104L,44100L,882000L))compare(0,n)
            repeat(80){i->val start=rng.nextInt(count-1).toLong();val len=if(i%10==0)1L else rng.nextInt(1,44100*2).toLong();compare(start,minOf(start+len,count.toLong()))}
            check(runCatching{prepared.prepare(pcm,-1,100)}.isFailure)
            check(runCatching{prepared.prepare(pcm,0,count+1L)}.isFailure)
            check(runCatching{prepared.prepare(pcm,100,10)}.isFailure)
            try{Thread.currentThread().interrupt();check(runCatching{prepared.prepare(pcm,44100,88200)}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
        }
        println("PASS: 90 bit-exact PCM window comparisons, silence, anti-phase, one-sided stereo, short input, bounds and cancellation")
    }finally{file.delete()}
}
