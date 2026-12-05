package app.remix.player
import java.io.File
fun main(){
    languageTags()
    val file=File.createTempFile("pcm-cache",".pcm")
    try{
        file.writeBytes(ByteArray(2_000_000){(it%251).toByte()})
        val missing=File(file.parentFile,file.name+".missing")
        check(!missing.exists())
        val vanished=object:File(missing.path){override fun length()=256L}
        check(TranscriptReuse.fingerprint(vanished)==null)
        val unreadable=object:File(missing.path){override fun length():Long=throw SecurityException("fixture")}
        check(TranscriptReuse.fingerprint(unreadable)==null)
        for(n in listOf(1,63,64,65,65535,65536,65537,2_000_000)){
            val bytes=ByteArray(n){(it*37).toByte()}
            file.writeBytes(bytes)
            val expected=java.security.MessageDigest.getInstance("SHA-256").digest(bytes).joinToString(""){"%02x".format(it)}
            check(TranscriptReuse.fingerprint(file)==expected)
        }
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
        val multi=TranscriptReuse()
        val keys=(0..350).map{key.copy(pcmSha="pcm-$it")}
        for(k in keys.take(8))multi.put(k,"lyrics-"+k.pcmSha)
        check(multi.get(keys[0])=="lyrics-pcm-0")
        multi.put(keys[8],"lyrics-pcm-8")
        check(multi.get(keys[1])==null&&multi.get(keys[0])=="lyrics-pcm-0")
        for(k in keys.drop(9))multi.put(k,"lyrics-"+k.pcmSha)
        check(keys.take(343).all{multi.get(it)==null})
        check(keys.takeLast(8).all{multi.get(it)=="lyrics-"+it.pcmSha})
        val large=TranscriptReuse()
        large.put(keys[0],"a".repeat(200000));large.put(keys[1],"b".repeat(200000))
        check(large.get(keys[0])!=null)
        large.put(keys[2],"c")
        check(large.get(keys[1])==null&&large.get(keys[0])!=null)
        large.put(keys[0],"x".repeat(200001))
        check(large.get(keys[0])==null&&large.get(keys[2])=="c")
        large.put(keys[2]," ");check(large.get(keys[2])==null)
        val workers=java.util.concurrent.Executors.newFixedThreadPool(4)
        try{
            val tasks=(0..31).map{i->workers.submit{
                repeat(1000){val k=keys[(i+it)%keys.size];multi.put(k,k.pcmSha);val v=multi.get(k);check(v==null||v==k.pcmSha)}
            }}
            tasks.forEach{it.get()}
        }finally{workers.shutdownNow()}
        check(TranscriptReuse.language("aleksandr rybak fairytale na russkom",null)=="ru")
        check(TranscriptReuse.language("Miss Wanna-Die [rus]",null)=="ru")
        check(TranscriptReuse.language("Russia",null)=="auto")
        check(TranscriptReuse.language("Fairytale",null)=="auto")
        check(TranscriptReuse.language("English title",listOf("Это русская речь и много слов"))=="ru")
        check(TranscriptReuse.language("Кукушка",listOf("This is an English line with many words"))=="auto")
        println("PASS: 200000 cache hit/miss checks, content change, cancellation, bounds, explicit Russian tags")
    }finally{file.delete()}
}

private fun languageTags(){
    val titles=listOf("Fairytale", "Miss Wanna-Die", "STAY", "Remix 2026")
    val wrappers=listOf("[%s]", "(%s)", "【%s】", "［%s］", "（%s）")
    val russian=listOf("ru","rus","russian","рус","русский")
    val english=listOf("en","eng","english","англ","английский")
    var count=0
    fun expect(title:String,known:List<String>?,expected:String){val actual=TranscriptReuse.language(title,known);check(actual==expected){"$title / $known: $actual != $expected"};count++}
    for(t in titles)for(w in wrappers)for(tag in russian+english)for(v in listOf(tag,tag.uppercase(java.util.Locale.ROOT),"  $tag  ")){
        val suffix=w.format(v);val isRu=tag in russian
        expect("$t $suffix",null,if(isRu)"ru" else "en")
        expect("$t $suffix",listOf("This is an English line with many words"),"auto")
        expect("$t $suffix",listOf("Это русская речь и много слов"),if(isRu)"ru" else "auto")
    }
    for(t in titles)for(w in wrappers){expect("$t ${w.format("RU")} [EN]",null,"auto");expect("$t ${w.format("EN")} [RU]",null,"auto")}
    for(t in listOf("Russia","Englishman","RUSH","Run","English Rose","Russian Roulette"))expect(t,null,"auto")
    expect("Кукушка [EN]",null,"en");expect("Fairytale na russkom",null,"ru");expect("Fairytale (English cover)",null,"en");expect("Кукушка",null,"ru")
    expect("I Love Я",null,"auto");expect("Stay, I love Я",null,"auto");expect("Hello мир",null,"auto")
    expect("My song — Кукушка",null,"auto");expect("Кукушка live",null,"ru");expect("Я",null,"ru")
    println("PASS: $count translated-title language cases")
}
