package app.remix.player
fun main(){
    exactStampRegression()
    refinementCancellationRegression()
    unicodeCanonicalRegression()
    indentedCueRegression()
    val source="[ar:Artist]\n[offset:100]\n[00:02.00][00:05.00]<00:02.10>first <00:02.40>word\nuntimed\n[00:09]last\n"
    val shifted=LyricSync.shift(source,250)!!
    check(shifted=="[ar:Artist]\n[offset:100]\n[00:02.250][00:05.250]<00:02.350>first <00:02.650>word\nuntimed\n[00:09.250]last\n"){shifted}
    check(LyricSync.shift("[00:00.100]<00:00.200>one",-300)=="[00:00.000]<00:00.000>one")
    check(LyricSync.shift("plain",100)==null)
    check(LyricSync.shift(source,120001)==null)
    check(LyricSync.shift("[1440:00.000]end",1)==null)
    val session=LyricSync.Session(listOf("Привет,  мир!","One two"),10000)
    check(session.total==4&&session.nextWord=="Привет,"&&session.currentLine=="Привет,  мир!")
    check(!session.mark(-1)&&!session.mark(10001)&&session.build()==null)
    check(session.mark(100)&&!session.mark(100)&&!session.mark(99)&&session.mark(400))
    check(session.undo()==400L&&session.nextWord=="мир!"&&session.mark(500))
    check(session.mark(900)&&session.mark(1000)&&!session.mark(1200))
    check(session.build()=="[00:00.100]<00:00.100>Привет,  <00:00.500>мир!\n[00:00.900]<00:00.900>One <00:01.000>two")
    val ref="[ar:QA]\n[00:01.000]Hello, world!\n[00:04.000]Missing word\n[00:07.000]<00:07.100>Already <00:07.200>timed"
    fun w(t:Long,s:String)=LyricSync.MeasuredWord(t,s)
    val measured=listOf(w(1100,"hello"),w(1400,"WORLD"),w(4200,"missing"),w(7100,"already"),w(7200,"timed"))
    val enriched=LyricSync.enrich(ref,measured)!!
    check(enriched.lines==1&&enriched.words==2)
    check(enriched.raw=="[ar:QA]\n[00:01.000]<00:01.100>Hello, <00:01.400>world!\n[00:04.000]Missing word\n[00:07.000]<00:07.100>Already <00:07.200>timed"){enriched}
    check(LyricSync.enrich(ref,measured+listOf(w(1600,"hello"),w(1800,"world")))==null)
    check(LyricSync.enrich("[offset:200]\n"+ref,measured)==null)
    check(LyricSync.enrich("[00:01][00:04]Hello world",measured)==null)
    check(LyricSync.enrich("[00:01]Hello world\n[00:02]next",listOf(w(1100,"hello"),w(2100,"world")))==null)
    check(LyricSync.enrich("[00:01]Hello world",listOf(w(1100,"hello"),w(1100,"world")))==null)
    repeat(1000){n->val s=LyricSync.Session(listOf("a b c"),10000);check(s.mark(n.toLong()));check(s.mark(n+1L));check(s.undo()==n+1L);check(s.mark(n+2L));check(s.mark(n+3L));check(s.build()!!.contains(LyricSync.stamp(n+3L)))}
    val lineSession=LyricSync.Session(listOf("Привет,  мир!","—","One two"),10000,true)
    check(lineSession.total==2&&lineSession.nextWord=="Привет,  мир!")
    check(lineSession.mark(100)&&!lineSession.mark(100)&&lineSession.build()==null)
    check(lineSession.mark(800)&&lineSession.undo()==800L&&lineSession.mark(900))
    check(lineSession.build()=="[00:00.100]Привет,  мир!\n—\n[00:00.900]One two")
    repeat(2000){n->
        val l=LyricSync.Session(listOf("one two three","four five"),10000,true)
        check(l.mark(n.toLong())&&l.mark(n+100L))
        check(l.build()=="["+LyricSync.stamp(n.toLong())+"]one two three\n["+LyricSync.stamp(n+100L)+"]four five")
        check(!l.mark(n+200L)&&l.undo()==n+100L&&l.build()==null)
    }
    val imported="[00:01.00]Привет, мир!\n[00:04.00]Снова музыка"
    check(LyricSync.decodeTextFile(imported.replace("\n","\r\n").toByteArray())==imported)
    check(LyricSync.decodeTextFile(byteArrayOf(0xef.toByte(),0xbb.toByte(),0xbf.toByte())+imported.toByteArray())==imported)
    check(LyricSync.decodeTextFile(byteArrayOf(0xff.toByte(),0xfe.toByte())+imported.toByteArray(Charsets.UTF_16LE))==imported)
    check(LyricSync.decodeTextFile(byteArrayOf(0xfe.toByte(),0xff.toByte())+imported.toByteArray(Charsets.UTF_16BE))==imported)
    check(LyricSync.decodeTextFile(imported.toByteArray(java.nio.charset.Charset.forName("windows-1251")))==imported)
    check(LyricSync.decodeTextFile(byteArrayOf(0,1,2,65))==null)
    check(LyricSync.decodeTextFile("%PDF-1.6 fake".toByteArray())==null)
    check(LyricSync.decodeTextFile("<html>lyrics</html>".toByteArray())==null)
    check(LyricSync.decodeTextFile(ByteArray(600001))==null)
    check(LyricSync.decodeTextFile("a\n".repeat(1001).toByteArray())==null)
    println("PASS: UTF-8, BOM UTF-16, CP1251 Russian LRC and unsafe/oversized import rejection")
    println("PASS: 2000 measured manual line sessions, undo and incomplete draft protection")
    println("PASS: timestamp shifts, 1000 manual edit sequences, exact unique measured-word alignment, reject ambiguity and preserve unmatched lines")
}

private fun unicodeCanonicalRegression(){
    val pairs=listOf("мой" to "мои", "край" to "краи", "café" to "cafe", "mañana" to "manana", "Ångström" to "Angstrom", "naïve" to "naive")
    var matches=0;var rejects=0
    fun forms(s:String)=listOf(s,s.uppercase(java.util.Locale.ROOT),java.text.Normalizer.normalize(s,java.text.Normalizer.Form.NFD),java.text.Normalizer.normalize(s.uppercase(java.util.Locale.ROOT),java.text.Normalizer.Form.NFD))
    for((word,other) in pairs)for(reference in forms(word))for(observed in forms(word))for(punctuation in listOf("","!",",")){
        val raw="[00:01.000]$reference$punctuation мир\n[00:04.000]untouched"
        val result=LyricSync.enrich(raw,listOf(LyricSync.MeasuredWord(1100,observed),LyricSync.MeasuredWord(1400,"мир")))
        check(result!=null&&result.raw=="[00:01.000]<00:01.100>$reference$punctuation <00:01.400>мир\n[00:04.000]untouched"&&result.words==2&&result.lines==1){"canonical match: $reference / $observed"};matches++
        check(LyricSync.enrich(raw,listOf(LyricSync.MeasuredWord(1100,other),LyricSync.MeasuredWord(1400,"мир")))==null){"false match: $reference / $other"};rejects++
    }
    val decomposed="мои\u0306"
    val ambiguous=listOf(LyricSync.MeasuredWord(1100,"мой"),LyricSync.MeasuredWord(1200,"мир"),LyricSync.MeasuredWord(1300,decomposed),LyricSync.MeasuredWord(1400,"мир"))
    check(LyricSync.enrich("[00:01.000]мой мир",ambiguous)==null)
    check(LyricSync.enrich("[00:01.000]Ёлка мир",listOf(LyricSync.MeasuredWord(1100,"елка"),LyricSync.MeasuredWord(1400,"мир")))!=null)
    println("PASS: $matches canonical matches, $rejects distinct-word rejections, ambiguity and ё/е compatibility")
}

private fun indentedCueRegression(){
    var count=0
    fun w(t:Long,s:String)=LyricSync.MeasuredWord(t,s)
    for(indent in listOf(" ","  ","\t"," \t ","\u00a0"))for(i in 1..100){
        val middle=2000L+i
        val stamp=LyricSync.stamp(middle)
        val raw="[00:01.000]one two three\n$indent[$stamp]four five six\n[00:04.000]seven eight nine"
        val windows=LyricSync.refinementWindows(raw,6000)
        check(windows.map{it.start}==listOf(1000L,middle,4000L)&&windows[0].end==middle&&windows[1].end==4000L)
        val outside=listOf(w(1100,"one"),w(1200,"two"),w(middle+10,"three"))
        check(LyricSync.enrich(raw,outside)==null)
        val result=LyricSync.enrich(raw,listOf(w(middle+10,"four"),w(middle+20,"five"),w(middle+30,"six")))!!
        val marks=listOf(10L,20L,30L).map{LyricSync.stamp(middle+it)}
        check(result.lines==1&&result.words==3&&result.raw=="[00:01.000]one two three\n$indent[$stamp]<"+marks[0]+">four <"+marks[1]+">five <"+marks[2]+">six\n[00:04.000]seven eight nine")
        check(LyricSync.refinementWindows("[00:01.000]one two three\n$indent[00:02.000] [00:03.000]four five six",6000).isEmpty())
        check(LyricSync.refinementWindows("[00:02.000]one two three\n$indent[00:01.000]four five six",6000).isEmpty())
        count+=5
    }
    println("PASS: $count indented cue window, cross-boundary rejection, exact prefix preservation and ambiguous timestamp checks")
}


private class InterruptingWords(private val rows:List<LyricSync.MeasuredWord>,private val at:Int):AbstractList<LyricSync.MeasuredWord>(){
    override val size:Int get()=rows.size
    override fun get(index:Int):LyricSync.MeasuredWord { if(index==at)Thread.currentThread().interrupt();return rows[index] }
}
private fun refinementCancellationRegression(){
    val source="[00:01.000]one two three\n[00:04.000]four five six"
    val words=listOf("one","two","three","four","five","six").mapIndexed{i,s->LyricSync.MeasuredWord(if(i<3)1100L+i*100 else 4100L+(i-3)*100,s)}
    fun cancelled(name:String,block:()->Any?){
        try{val result=runCatching(block);check(result.exceptionOrNull() is InterruptedException&&Thread.currentThread().isInterrupted){"$name: $result"}}finally{Thread.interrupted()}
    }
    Thread.currentThread().interrupt();cancelled("pre-interrupted windows"){LyricSync.refinementWindows(source,6000)}
    Thread.currentThread().interrupt();cancelled("pre-interrupted enrich"){LyricSync.enrich(source,words)}
    repeat(200){n->
        val measured=words.map{it.copy(ms=it.ms+n)}
        check(LyricSync.refinementWindows(source,6000).size==2)
        check(LyricSync.enrich(source,measured)?.words==6)
        for(i in measured.indices)cancelled("interrupt during input $i"){LyricSync.enrich(source,InterruptingWords(measured,i))}
    }
    println("PASS: 1202 cancellation cases, 400 unchanged successful checks")
}

private fun exactStampRegression(){
    val r=kotlin.random.Random(167)
    val cases=listOf(Long.MIN_VALUE,-60000L,-1001L,-1000L,-999L,-1L,0L,1L,9L,10L,99L,100L,999L,1000L,59999L,60000L,599999L,600000L,86400000L,Long.MAX_VALUE)+List(100000){r.nextLong(0,86400001)}+List(10000){r.nextLong()}
    for(t in cases){
        val expected=String.format(java.util.Locale.ROOT,"%02d:%02d.%03d",t/60_000,t/1000%60,t%1000)
        check(LyricSync.stamp(t)==expected){"timestamp mismatch at $t"}
    }
    println("PASS: "+cases.size+" exact timestamp strings")
}
