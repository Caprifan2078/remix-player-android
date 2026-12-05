package app.remix.player
import android.content.*
import android.net.Uri
import java.nio.file.Files

fun main(){
    val uri=Uri("content://test/song")
    var tests=0
    fun scenario(run:(Context,Resolver)->Unit){
        val dir=Files.createTempDirectory("wave-race").toFile()
        val resolver=Resolver();val ctx=Context(dir,resolver)
        WaveReader.reads=0;WaveReader.onRead=null
        try{run(ctx,resolver);tests++}finally{dir.deleteRecursively();Thread.interrupted()}
    }
    fun warm(c:Context){check(WaveDiskCache.readOrDecode(c,uri)!!.all{it==.1f});check(WaveReader.reads==1)}
    scenario{c,r->warm(c);r.reads=0;r.onQuery={if(r.reads==1)r.modified=2};val v=WaveDiskCache.readOrDecode(c,uri);check(v==null){"Changed URI returned stale cache"};check(WaveReader.reads==1);r.onQuery=null;check(WaveDiskCache.readOrDecode(c,uri)!!.all{it==.2f})}
    scenario{c,r->WaveReader.onRead={r.modified=2};check(WaveDiskCache.readOrDecode(c,uri)==null){"Changed during decode returned stale final waveform"};check(c.cacheDir.walk().none{it.isFile})}
    scenario{c,r->warm(c);check(WaveDiskCache.readOrDecode(c,uri)!!.all{it==.1f});check(WaveReader.reads==1)}
    scenario{c,r->warm(c);r.modified=2;check(WaveDiskCache.readOrDecode(c,uri)!!.all{it==.2f});check(WaveReader.reads==2)}
    scenario{c,r->r.modified=0;check(WaveDiskCache.readOrDecode(c,uri)!!.all{it==.1f});check(c.cacheDir.walk().none{it.isFile})}
    scenario{c,r->warm(c);Thread.currentThread().interrupt();check(WaveDiskCache.readOrDecode(c,uri)==null);check(WaveReader.reads==1);check(Thread.currentThread().isInterrupted)}
    scenario{c,r->WaveReader.onRead={Thread.currentThread().interrupt()};check(WaveDiskCache.readOrDecode(c,uri)==null);check(c.cacheDir.walk().none{it.isFile})}
    scenario{c,r->warm(c);c.cacheDir.walk().first{it.isFile}.writeBytes(byteArrayOf(1,2,3));check(WaveDiskCache.readOrDecode(c,uri)!!.all{it==.1f});check(WaveReader.reads==2)}
    scenario{c,r->warm(c);r.reads=0;r.onQuery={if(r.reads==1)r.modified=0};check(WaveDiskCache.readOrDecode(c,uri)==null);check(WaveReader.reads==1)}
    scenario{c,r->r.modified=0;WaveReader.onRead={Thread.currentThread().interrupt()};check(WaveDiskCache.readOrDecode(c,uri)==null);check(Thread.currentThread().isInterrupted)}
    println("PASS: $tests actual WaveDiskCache scenarios with stub Android metadata and decoder")
}
