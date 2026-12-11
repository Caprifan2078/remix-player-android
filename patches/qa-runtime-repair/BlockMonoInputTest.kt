package app.remix.player

import java.io.ByteArrayInputStream
import java.io.EOFException
import java.io.InputStream
import kotlin.random.Random

private class Fragmented(data:ByteArray,private val step:Int,private val zeroEvery:Int=0):ByteArrayInputStream(data){
    var singles=0;var blocks=0
    override fun read():Int{singles++;return super.read()}
    override fun read(b:ByteArray,off:Int,len:Int):Int{
        blocks++
        if(zeroEvery>0&&blocks%zeroEvery==0)return 0
        return super.read(b,off,minOf(len,step))
    }
}
private fun old(input:InputStream,adaptive:Boolean,emit:(Short)->Unit){
    val rs=StemCore.Resampler(44100,16000){l,_->emit(StemCore.pcm(l))}
    fun sample(x:Double){val f=x.toFloat();rs.frame(f,f)}
    val mono=if(adaptive)AnalysisMono(::sample)else null
    while(true){
        val lo=input.read();if(lo<0)break;val hi=input.read();if(hi<0)throw EOFException()
        val l=(lo or (hi shl 8)).toShort();val r=StemCore.readShort(input)
        if(mono!=null)mono.frame(l/32768.0,r/32768.0)else sample((l.toInt()+r.toInt())/65536.0)
    }
    mono?.finish();rs.finish()
}
fun main(){
    val data=Random(471).nextBytes(44100*2*4)
    for(adaptive in listOf(false,true))for(size in listOf(0,1,2,3,4,7,8,4096,65535,65536,data.size)){
        val samples=data.copyOf(size)
        val expected=ArrayList<Short>();val ex=runCatching{old(ByteArrayInputStream(samples),adaptive){expected.add(it)}}.exceptionOrNull()
        for(step in listOf(1,2,3,7,8191,65536)){
            val actual=ArrayList<Short>();val got=runCatching{SubtitleCore.mono16k(Fragmented(samples,step,zeroEvery=7),adaptive){actual.add(it)}}.exceptionOrNull()
            check((ex==null&&got==null)||(ex is EOFException&&got is EOFException)){"EOF mismatch size=$size step=$step"}
            check(actual==expected){"PCM mismatch adaptive=$adaptive size=$size step=$step"}
        }
    }
    val previous=Fragmented(data,65536);old(previous,true){}
    val current=Fragmented(data,65536);SubtitleCore.mono16k(current,true){}
    check(previous.singles==data.size+1&&current.singles==0&&current.blocks<20)
    Thread.currentThread().interrupt()
    try{SubtitleCore.mono16k(ByteArrayInputStream(ByteArray(0))){};error("Cancellation ignored")}catch(_:IllegalStateException){}finally{Thread.interrupted()}
    println("PASS: bit-identical adaptive/nonadaptive mono, fragmented and truncated inputs; old single reads=${previous.singles}, new block reads=${current.blocks}")
}
