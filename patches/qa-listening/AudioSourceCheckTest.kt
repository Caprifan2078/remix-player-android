package app.remix.player

import java.io.*
import kotlin.random.Random
import app.remix.player.AudioSourceCheck.Access

fun main(args:Array<String>){
    val rng=Random(178)
    var reads=0;var closes=0;var grants=0;var probes=0
    repeat(10000){i->
        val expected=Access.entries[i%Access.entries.size]
        fun open():InputStream?=when(expected){
            Access.DENIED->throw SecurityException()
            Access.UNAVAILABLE->if(i%2==0)null else throw FileNotFoundException()
            Access.IO_ERROR->object:InputStream(){override fun read():Int{reads++;throw IOException()};override fun close(){closes++}}
            else->object:InputStream(){override fun read():Int{reads++;return if(expected==Access.EMPTY)-1 else rng.nextInt(0,256)};override fun close(){closes++}}
        }
        val beforeGrants=grants;val beforeReads=reads;val beforeCloses=closes
        val result=AudioSourceCheck.prepare(::open){grants++;if(expected==Access.GRANT_FAILED)throw SecurityException()}
        check(result==expected)
        check(grants-beforeGrants==if(expected in listOf(Access.READY,Access.GRANT_FAILED))1 else 0)
        val stream=expected !in listOf(Access.DENIED,Access.UNAVAILABLE)
        check(reads-beforeReads==if(stream)1 else 0);check(closes-beforeCloses==if(stream)1 else 0)
        val beforeProbes=probes
        val report=AudioSourceCheck.inspect(::open){probes++;listOf("video/avc","audio/mpeg")}
        check(report.access==(if(expected==Access.GRANT_FAILED)Access.READY else expected))
        check(probes-beforeProbes==if(expected in listOf(Access.READY,Access.GRANT_FAILED))1 else 0)
        if(report.access==Access.READY)check(report.inspected&&report.audioMime=="audio/mpeg")else check(!report.inspected&&report.audioMime==null)
    }
    fun bytes()=ByteArrayInputStream(byteArrayOf(1,2,3))
    check(AudioSourceCheck.inspect(::bytes){listOf("video/avc")}.let{it.inspected&&it.audioMime==null})
    check(AudioSourceCheck.inspect(::bytes){throw IOException()}.let{!it.inspected&&it.access==Access.READY})
    check(AudioSourceCheck.inspect(::bytes){throw SecurityException()}.access==Access.DENIED)
    check(AudioSourceCheck.inspect(::bytes){throw FileNotFoundException()}.access==Access.UNAVAILABLE)
    check(AudioSourceCheck.access{object:ByteArrayInputStream(byteArrayOf(1)){override fun close(){throw IOException()}}}==Access.IO_ERROR)
    // Verify cancellation is not misclassified as a source error.
    repeat(1000){
        val error=runCatching{AudioSourceCheck.prepare({throw InterruptedException()}){error("grant after cancellation")}}.exceptionOrNull();check(error is InterruptedException)
        Thread.currentThread().interrupt();try{check(runCatching{AudioSourceCheck.access{error("opened cancelled source")}}.exceptionOrNull() is InterruptedException);check(Thread.currentThread().isInterrupted)}finally{Thread.interrupted()}
        check(runCatching{AudioSourceCheck.inspect(::bytes){throw InterruptedException()}}.exceptionOrNull() is InterruptedException)
    }
    println("PASS 10000 source/permission pairs and 10000 inspection cases, $reads bounded reads/$closes closes, 3000 cancellation assertions")
    if(args.isNotEmpty()){
        val dir=File(args[0]);for(name in listOf("sample.mp3","sample.wav","sample.flac","sample.m4a","sample.ogg","broken.mp3")){
            val file=File(dir,name);val before=file.readBytes()
            val r=AudioSourceCheck.inspect({file.inputStream()},{
                val p=ProcessBuilder("ffprobe","-v","error","-select_streams","a","-show_entries","stream=codec_name","-of","csv=p=0",file.absolutePath).redirectErrorStream(true).start()
                val lines=p.inputStream.bufferedReader().use{it.readLines()};check(p.waitFor()==0);lines.map{"audio/$it"}
            })
            check(r.access==Access.READY);check((r.audioMime!=null)==(name!="broken.mp3"));check(file.readBytes().contentEquals(before))
            println("$name: ${r.message()}")
        }
        check(AudioSourceCheck.access{File(dir,"empty.mp3").inputStream()}==Access.EMPTY)
        check(AudioSourceCheck.access{File(dir,"missing.mp3").inputStream()}==Access.UNAVAILABLE)
        println("PASS 5 actual audio formats, malformed, empty and missing files; byte-identical sources")
    }
}
