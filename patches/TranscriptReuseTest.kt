package app.remix.player
import java.io.File
fun main(){
    val file=File.createTempFile("pcm-cache",".pcm")
    try{
        file.writeBytes(ByteArray(2_000_000){(it%251).toByte()})
        val first=TranscriptReuse.fingerprint(file)!!
        val cache=TranscriptReuse();val key=TranscriptReuse.Key(first,"model","ru",3,false)
        check(cache.get(key)==null)
        cache.put(key,"[00:00.000]Текст")
        repeat(100_000){check(cache.get(key)=="[00:00.000]Текст");check(cache.get(key.copy(language="en"))==null)}
        check(cache.get(key.copy(modelSha="other"))==null&&cache.get(key.copy(beam=1))==null&&cache.get(key.copy(vocals=true))==null)
        check(TranscriptReuse.fingerprint(file)==first)
        java.io.RandomAccessFile(file,"rw").use{it.seek(100);it.write(123)}
        val changed=TranscriptReuse.fingerprint(file)!!;check(changed!=first&&cache.get(key.copy(pcmSha=changed))==null)
        try{Thread.currentThread().interrupt();check(runCatching{cache.get(key)}.exceptionOrNull() is InterruptedException);check(runCatching{cache.put(key,"bad")}.exceptionOrNull() is InterruptedException);check(runCatching{TranscriptReuse.fingerprint(file)}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
        check(cache.get(key)=="[00:00.000]Текст")
        cache.put(key,"x".repeat(200001));check(cache.get(key)==null)
        check(TranscriptReuse.language("aleksandr rybak fairytale na russkom",null)=="ru")
        check(TranscriptReuse.language("Miss Wanna-Die [rus]",null)=="ru")
        check(TranscriptReuse.language("Russia",null)=="auto")
        check(TranscriptReuse.language("Fairytale",null)=="auto")
        check(TranscriptReuse.language("English title",listOf("Это русская речь и много слов"))=="ru")
        check(TranscriptReuse.language("Кукушка",listOf("This is an English line with many words"))=="auto")
        println("PASS: 200000 cache hit/miss checks, content change, cancellation, bounds, explicit Russian tags")
    }finally{file.delete()}
}
