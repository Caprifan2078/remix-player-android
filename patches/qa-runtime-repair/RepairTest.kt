package app.remix.player
import java.io.File
import java.net.ServerSocket
import java.net.URL
import java.net.URI
import java.net.HttpURLConnection
import java.security.MessageDigest
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference
import kotlin.concurrent.thread

fun main(){
    val root=kotlin.io.path.createTempDirectory("remix-repair-").toFile()
    try{
        val cacheDir=File(root,"transcripts")
        val key=TranscriptReuse.Key("a".repeat(64),"b".repeat(64),"auto",1,false)
        val text="[00:00.10]test 🎵"
        TranscriptReuse(cacheDir).put(key,text)
        check(TranscriptReuse(cacheDir).get(key)==text)
        for(other in listOf(key.copy(pcmSha="c".repeat(64)),key.copy(modelSha="d".repeat(64)),key.copy(language="ru"),key.copy(beam=3),key.copy(vocals=true)))check(TranscriptReuse(cacheDir).get(other)==null)
        val entry=cacheDir.listFiles()!!.single();val bytes=entry.readBytes();bytes[bytes.lastIndex]=(bytes.last().toInt() xor 1).toByte();entry.writeBytes(bytes)
        check(TranscriptReuse(cacheDir).get(key)==null)
        repeat(40){i->TranscriptReuse(cacheDir).put(key.copy(pcmSha=i.toString(16).padStart(64,'0')),text+i)}
        check(cacheDir.listFiles()!!.count{it.name.length==64}<=32)
        val before=cacheDir.listFiles()!!.size;Thread.currentThread().interrupt();try{check(runCatching{TranscriptReuse(cacheDir).put(key,text)}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()};check(cacheDir.listFiles()!!.size==before)
        println("PASS transcript restart, five key isolation dimensions, corruption, entry cap and interruption")
        val repeated=List(12){"Same chorus"};var requests=0
        val rows=ContextualLyricLines.translate(repeated,{block->requests++;block.lines().joinToString("\n"){"translation-$requests"}})
        check(rows.size==12&&rows.distinct().size==1&&requests==1)
        val context=(1..12).map{if(it%6==1)"Ambiguous word" else "context $it"};requests=0
        val distinct=ContextualLyricLines.translate(context,{block->requests++;block.lines().joinToString("\n"){"result-$requests"}})
        check(requests==2&&distinct[0]!=distinct[6]);println("PASS repeated context uses one request, different contexts remain independent")
        repeat(3){attempt->
            val server=ServerSocket(0,1,java.net.InetAddress.getLoopbackAddress());val headers=CountDownLatch(1);val release=CountDownLatch(1)
            val serverThread=thread(isDaemon=true){server.accept().use{sock->sock.soTimeout=5000;val reader=sock.getInputStream().bufferedReader();while(true){val line=reader.readLine()?:break;if(line.isEmpty())break};sock.getOutputStream().apply{write("HTTP/1.1 200 OK\r\nContent-Length: 4\r\nConnection: close\r\n\r\n".toByteArray());flush()};headers.countDown();release.await(10,TimeUnit.SECONDS)}}
            val file=File(root,"cancel-$attempt.bin");val result=AtomicReference<Throwable?>()
            val worker=thread{try{WhisperDownload.transfer(URI("https://huggingface.co/test"),file,4,"0".repeat(64),{_,_->},open={URL("http://127.0.0.1:${server.localPort}/").openConnection() as HttpURLConnection},pause={})}catch(t:Throwable){result.set(t)}}
            try{check(headers.await(5,TimeUnit.SECONDS));Thread.sleep(150);val start=System.nanoTime();worker.interrupt();worker.join(2000);check(!worker.isAlive){"HTTP cancellation still stalled"};check(result.get() is InterruptedException&&!file.exists());println("PASS stalled body cancellation ${((System.nanoTime()-start)/1000000)}ms; partial removed")}
            finally{release.countDown();worker.join(5000);server.close();serverThread.join(1000)}
        }
        val server=ServerSocket(0,1,java.net.InetAddress.getLoopbackAddress());val payload=byteArrayOf(1,2,3,4)
        val st=thread(isDaemon=true){server.accept().use{sock->val r=sock.getInputStream().bufferedReader();while(true){val line=r.readLine()?:break;if(line.isEmpty())break};sock.getOutputStream().apply{write("HTTP/1.1 200 OK\r\nContent-Length: 4\r\nConnection: close\r\n\r\n".toByteArray());write(payload,0,2);flush();Thread.sleep(800);write(payload,2,2);flush()}}}
        try{val f=File(root,"normal.bin");val sha=MessageDigest.getInstance("SHA-256").digest(payload).joinToString(""){"%02x".format(it.toInt() and 255)};WhisperDownload.transfer(URI("https://huggingface.co/test"),f,4,sha,{_,_->},open={URL("http://127.0.0.1:${server.localPort}/").openConnection() as HttpURLConnection});check(f.readBytes().contentEquals(payload));println("PASS normal delayed response and SHA-256")}
        finally{server.close();st.join(1000)}
    }finally{root.deleteRecursively()}
}
