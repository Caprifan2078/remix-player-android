package app.remix.player
import java.io.*
import kotlin.random.Random
fun main(){
 cancellationDeliveryBoundaries()
 fun wav(rate:Int=16000,odd:Boolean=true):ByteArray {
  val b=ByteArrayOutputStream();fun tag(s:String){b.write(s.toByteArray())};fun num(n:Int,k:Int){repeat(k){b.write(n ushr (it*8) and 255)}}
  tag("RIFF");num(36+6+(if(odd)10 else 0),4);tag("WAVE");tag("fmt ");num(16,4);num(1,2);num(1,2);num(rate,4);num(rate*2,4);num(2,2);num(16,2)
  if(odd){tag("JUNK");num(1,4);num(3,1);num(0,1)};tag("data");num(6,4);num(0x8000,2);num(0,2);num(0x7fff,2);return b.toByteArray()
 }
 val f=File.createTempFile("pcm-test", ".raw")
 try{
  check(WhisperPcmWave.copyMono16k(wav().inputStream(),f));check(f.length()==6L)
  val s=mutableListOf<Short>();f.inputStream().use{WhisperPcmWave.emitMono16k(it,6){s.add(it)}};check(s==listOf(Short.MIN_VALUE,0.toShort(),Short.MAX_VALUE))
  check(!WhisperPcmWave.copyMono16k(wav(44100).inputStream(),f));check(f.length()==6L)
  check(!WhisperPcmWave.copyMono16k("not wav".byteInputStream(),f))
  check(runCatching{WhisperPcmWave.copyMono16k(wav().dropLast(1).toByteArray().inputStream(),f)}.exceptionOrNull() is EOFException)
  check(runCatching{WhisperPcmWave.emitMono16k(byteArrayOf(0).inputStream(),2){}}.exceptionOrNull() is EOFException)
  fun expectCancellation(label:String,action:()->Unit){
   try{val error=runCatching(action).exceptionOrNull();check(error is InterruptedException){"$label: $error"};check(Thread.currentThread().isInterrupted){"$label: lost interrupt flag"}}
   finally{Thread.interrupted()}
  }
  expectCancellation("copy pre-cancelled"){Thread.currentThread().interrupt();WhisperPcmWave.copyMono16k(wav().inputStream(),f)}
  expectCancellation("emit pre-cancelled"){Thread.currentThread().interrupt();WhisperPcmWave.emitMono16k(ByteArray(2).inputStream(),2){error("emitted after cancellation")}}
  expectCancellation("emit during callback"){WhisperPcmWave.emitMono16k(ByteArray(2).inputStream(),2){Thread.currentThread().interrupt()}}
  println("PASS: direct WAV PCM, signed samples, odd chunks, unsupported rates, truncation and 3 typed cancellation cases")
 }finally{f.delete()}
}

private fun cancellationDeliveryBoundaries(){
    var emitted=0
    try {
        val ex=runCatching{WhisperPcmWave.emitMono16k(ByteArray(8192).inputStream(),8192){emitted++;if(emitted==1)Thread.currentThread().interrupt()}}.exceptionOrNull()
        println("cancelled at sample 1, delivered $emitted samples")
        check(ex is InterruptedException&&Thread.currentThread().isInterrupted&&emitted==1)
    }finally{Thread.interrupted()}
    for(stop in listOf(1,2,63,64,127,255,4095,4096,4097,8192)){
        var n=0
        try{val ex=runCatching{WhisperPcmWave.emitMono16k(ByteArray(16384).inputStream(),16384){n++;if(n==stop)Thread.currentThread().interrupt()}}.exceptionOrNull();check(ex is InterruptedException&&n==stop&&Thread.currentThread().isInterrupted)}finally{Thread.interrupted()}
    }
    val src=object:ByteArrayInputStream(ByteArray(8192)){
        override fun read(b:ByteArray,off:Int,len:Int):Int=super.read(b,off,len).also{Thread.currentThread().interrupt()}
    }
    try{val ex=runCatching{WhisperPcmWave.emitMono16k(src,8192){error("emitted after input cancellation")}}.exceptionOrNull();check(ex is InterruptedException&&Thread.currentThread().isInterrupted)}finally{Thread.interrupted()}
    val rng=Random(154)
    repeat(1000){val data=ByteArray(2*rng.nextInt(1,9000));rng.nextBytes(data);var offset=0;WhisperPcmWave.emitMono16k(data.inputStream(),data.size.toLong()){val expected=((data[offset].toInt() and 255) or (data[offset+1].toInt() shl 8)).toShort();check(it==expected);offset+=2};check(offset==data.size)}
    println("PASS: 12 cancellation cases; 1000 randomized exact PCM streams")
}
