package app.remix.player
fun autoAlignmentTest(){
    compatibilityWordTiming()
    unrelatedTimestampTies()
    fun w(t:Long,s:String)=LyricSync.MeasuredWord(t,s)
    val lyrics=listOf("Снова, мы вдвоём!","И снова слышим музыку")
    val heard=listOf(w(500,"intro"),w(1800,"снова"),w(2200,"мы"),w(2600,"вдвоем"),w(3200,"noise"),w(4700,"и"),w(5000,"снова"),w(5500,"слышим"),w(5800,"музыку"))
    val aligned=AutoLyricAlignment.align(lyrics,heard,10000)?:error("No match")
    check(aligned.raw=="[00:01.800]<00:01.800>Снова, <00:02.200>мы <00:02.600>вдвоём!\n[00:04.700]<00:04.700>И <00:05.000>снова <00:05.500>слышим <00:05.800>музыку")
    check(aligned.words==7&&aligned.lines==2&&aligned.wordLevel)
    check(AutoLyricAlignment.align(lyrics,heard.filter{it.text!="мы"},10000)==null)
    check(AutoLyricAlignment.align(lyrics,heard+heard.map{it.copy(ms=it.ms+10000)},20000)==null)
    check(AutoLyricAlignment.align(lyrics,heard.reversed(),10000)==null)
    check(AutoLyricAlignment.align(lyrics,heard,5000)==null)
    check(AutoLyricAlignment.align(listOf("one two"),listOf(w(1,"one"),w(2,"two")),100)==null)
    val repeats=listOf("a b c","a b c")
    val repeated=(0..5).map{w(it*500L+1000,"abc"[it%3].toString())}
    check(AutoLyricAlignment.align(repeats,repeated,10000)?.words==6)
    check(AutoLyricAlignment.align(repeats,repeated+repeated.take(3).map{it.copy(ms=it.ms+6000)},10000)==null)
    repeat(1000){n->val scale=1+(n%8);val shifted=heard.map{it.copy(ms=it.ms*scale+n)};val got=AutoLyricAlignment.align(lyrics,shifted,100000+n.toLong());check(got!=null);check(got.raw.contains(LyricSync.stamp(1800L*scale+n)))}
    val imperfect=listOf("one two three four five","six seven eight nine ten")
    val partial=listOf("one","two","wrong","four","five","six","seven","eight","nine","ten").mapIndexed{i,x->w(1000L+i*500,x)}
    val fallback=AutoLyricAlignment.align(imperfect,partial,10000)?:error("No line fallback")
    check(!fallback.wordLevel&&fallback.words==0&&fallback.raw=="[00:01.000]one two three four five\n[00:03.500]six seven eight nine ten")
    check(AutoLyricAlignment.align(imperfect,partial.mapIndexed{i,x->if(i==0)x.copy(text="wrong")else x},10000)==null)
    check(AutoLyricAlignment.align(imperfect,partial+partial.map{it.copy(ms=it.ms+10000)},20000)==null)
    val gapLine="Мы снова вместе слышим тихую музыку"
    val gapWords=gapLine.split(' ')
    fun gapHeard(xs:List<String>,offset:Long=1000L)=xs.mapIndexed{i,x->LyricSync.MeasuredWord(offset+500L*i,x)}
    fun gapTest(xs:List<String>)=AutoLyricAlignment.align(listOf(gapLine),gapHeard(xs),10000)
    val deleted=gapWords.filterIndexed{i,_->i!=2}
    check(gapTest(deleted)?.raw=="[00:01.000]$gapLine")
    val inserted=gapWords.take(3)+"лишнее"+gapWords.drop(3)
    check(gapTest(inserted)?.raw=="[00:01.000]$gapLine")
    check(gapTest(gapWords)?.wordLevel==true)
    check(gapTest(gapWords.drop(1))==null)
    check(gapTest(gapWords.dropLast(1))==null)
    check(gapTest(gapWords.filterIndexed{i,_->i!=2&&i!=3})==null)
    check(AutoLyricAlignment.align(listOf(gapLine),gapHeard(deleted)+gapHeard(deleted,6000L),12000)==null)
    check(AutoLyricAlignment.align(listOf(gapLine),gapHeard(deleted).mapIndexed{i,w->if(i>=3)w.copy(ms=w.ms+9000)else w},20000)==null)
    val other="Теперь слышны совсем другие новые звуки"
    val otherWords=other.split(' ')
    for(n in 0 until 2000){
        val gap=1+n%4
        val a=gapWords.filterIndexed{i,_->i!=gap}
        val b=otherWords.take(gap)+"ошибка"+otherWords.drop(gap)
        val start=1000L+n
        val result=AutoLyricAlignment.align(listOf(gapLine,other),gapHeard(a,start)+gapHeard(b,start+5000L),20000)
        check(result!=null&&!result.wordLevel&&result.words==0&&result.lines==2)
        check(result.raw=="["+LyricSync.stamp(start)+"]"+gapLine+"\n["+LyricSync.stamp(start+5000L)+"]"+other)
    }
    val fast="раз два три четыре пять шесть семь восемь девять десять одиннадцать двенадцать"
    val fastWords=fast.split(' ')
    val missing=fastWords.filterIndexed{i,_->i!=3&&i!=7}
    val measured=missing.mapIndexed{i,x->w(1000L+i*105,x)}
    val fastResult=AutoLyricAlignment.align(listOf(fast),measured,5000)?:error("Fast line with two interior drops should align")
    check(!fastResult.wordLevel&&fastResult.raw=="[00:01.000]$fast")
    check(AutoLyricAlignment.align(listOf(fast),measured.mapIndexed{i,x->if(i==0)x.copy(text="ошибка")else x},5000)==null)
    check(AutoLyricAlignment.align(listOf(fast),measured+measured.map{it.copy(ms=it.ms+3000)},8000)==null)
    // Fast recognizers can quantize two word onsets to the same timestamp.
    val tie=heard.mapIndexed{i,x->if(i==2)x.copy(ms=heard[1].ms)else x}
    val tied=AutoLyricAlignment.align(lyrics,tie,10000)?:error("Tied ASR timestamps must retain measured line timing")
    check(!tied.wordLevel&&tied.raw=="[00:01.800]Снова, мы вдвоём!\n[00:04.700]И снова слышим музыку")
    check(AutoLyricAlignment.align(lyrics,heard.map{it.copy(ms=1000)},10000)==null)
    val dash=listOf("Снова, — мы вдвоём!","И снова слышим музыку")
    val dashed=AutoLyricAlignment.align(dash,heard,10000)?:error("Standalone punctuation must not require spoken evidence")
    check(dashed.wordLevel&&dashed.words==7&&dashed.raw.contains(" — <00:02.200>мы"))
    repeat(2000){n->
        val moved=tie.map{it.copy(ms=it.ms+n)}
        check(AutoLyricAlignment.align(lyrics,moved,20000)?.wordLevel==false)
    }
    // Real segment onsets are useful even when the recognizer omitted every word mark.
    val phrases=listOf(
        AutoLyricAlignment.MeasuredPhrase(500,"intro"),
        AutoLyricAlignment.MeasuredPhrase(1800,"снова мы"),
        AutoLyricAlignment.MeasuredPhrase(2600,"вдвоем"),
        AutoLyricAlignment.MeasuredPhrase(4700,"и снова слышим музыку"))
    val segmentMatch=AutoLyricAlignment.alignPhrases(lyrics,phrases,10000)?:error("Segment-only fallback lost real line onsets")
    check(!segmentMatch.wordLevel&&segmentMatch.words==0&&segmentMatch.raw=="[00:01.800]Снова, мы вдвоём!\n[00:04.700]И снова слышим музыку")
    check(AutoLyricAlignment.alignPhrases(lyrics,phrases.drop(2),10000)==null)
    check(AutoLyricAlignment.alignPhrases(lyrics,phrases+phrases.map{it.copy(ms=it.ms+10000)},20000)==null)
    check(AutoLyricAlignment.alignPhrases(lyrics,listOf(AutoLyricAlignment.MeasuredPhrase(1000,"снова мы вдвоем и снова слышим музыку")),10000)==null)
    check(AutoLyricAlignment.alignPhrases(lyrics,phrases.map{it.copy(ms=1000)},10000)==null)
    repeat(2000){n->
        val moved=phrases.map{it.copy(ms=it.ms+n)}
        val got=AutoLyricAlignment.alignPhrases(lyrics,moved,20000)
        check(got?.wordLevel==false&&got.raw.startsWith("["+LyricSync.stamp(1800L+n)+"]"))
    }
    println("PASS: 2000 segment-only line timings, split phrases, ambiguous chorus and no invented word timestamps")
    println("PASS: 2000 quantized fast-vocal timelines, punctuation, and ambiguous tied-line rejection")
    println("PASS: fast long lines tolerate two internal omissions; no fabricated word timestamps")
    println("PASS: 2000 mixed gap cases, exact timing and ambiguity rejection")
    println("PASS: exact measured alignment, Russian spelling, repeats, ambiguity rejection, missing words, duration bounds and 1000 scaled timelines")
}

private fun unrelatedTimestampTies(){
    val lyrics=listOf("one two three","four five six")
    fun w(t:Long,s:String)=LyricSync.MeasuredWord(t,s)
    val heard=listOf(w(1000,"one"),w(1200,"two"),w(1400,"three"),w(2000,"four"),w(2200,"five"),w(2400,"six"))
    val base=AutoLyricAlignment.align(lyrics,heard,10000)!!
    check(base.wordLevel&&base.words==6)
    val cases=listOf(listOf(w(100,"noise"),w(100,"other"))+heard,heard+listOf(w(3000,"noise"),w(3000,"other")),heard.take(3)+listOf(w(1600,"noise"),w(1600,"other"))+heard.drop(3),heard.take(3)+listOf(w(1400,"noise"))+heard.drop(3))
    check(AutoLyricAlignment.align(lyrics,cases.first(),10000)==base){"unrelated tie lost exact word timing"}
    var count=0
    repeat(250){i->
        fun shift(list:List<LyricSync.MeasuredWord>)=list.map{it.copy(ms=it.ms+i)}
        val expected=AutoLyricAlignment.align(lyrics,shift(heard),10000)!!
        for(h in cases){check(AutoLyricAlignment.align(lyrics,shift(h),10000)==expected);count++}
        val tie=heard.mapIndexed{j,v->if(j==1)v.copy(ms=1000)else v}
        val fallback=AutoLyricAlignment.align(lyrics,shift(tie),10000)!!
        check(!fallback.wordLevel&&fallback.words==0);count++
        check(AutoLyricAlignment.align(lyrics,shift(heard+heard.map{it.copy(ms=it.ms+3000)}),10000)==null);count++
    }
    println("PASS $count cases: 1000 unrelated ties, 250 selected ties, 250 ambiguous repeated sequences")
}

private fun compatibilityWordTiming(){
    val tokens=listOf("㍿" to "株式会社", "㈱" to "株", "㎏" to "kg", "㏂" to "am", "㍻" to "平成", "ﬁ" to "fi", "Ａ" to "A", "①" to "1")
    var count=0
    for((symbol,spoken) in tokens)for(i in 0 until 100){
        val words=listOf("one",symbol,"three","four","five")
        val heard=listOf("one",spoken,"three","four","five").mapIndexed{j,s->LyricSync.MeasuredWord(1000L+i+j*200,s)}
        val got=AutoLyricAlignment.align(listOf(words.joinToString(" ")),heard,10000)!!
        check(got.wordLevel&&got.words==5){"lost word-level timing for $symbol: $got"}
        val expected="["+LyricSync.stamp(heard.first().ms)+"]"+words.indices.joinToString(" "){j->"<"+LyricSync.stamp(heard[j].ms)+">"+words[j]}
        check(got.raw==expected){got.raw}
        count++
    }
    val only=listOf("㍿","㈱","㎏","㏂","㍻")
    val heard=listOf("株式会社","株","kg","am","平成").mapIndexed{j,s->LyricSync.MeasuredWord(1000L+j*200,s)}
    check(AutoLyricAlignment.align(listOf(only.joinToString(" ")),heard,10000)?.wordLevel==true);count++
    val plain="мой мир здесь сегодня снова"
    val different=listOf("мои","мир","здесь","сегодня","снова").mapIndexed{j,s->LyricSync.MeasuredWord(1000L+j*200,s)}
    check(AutoLyricAlignment.align(listOf(plain),different,10000)==null);count++
    println("PASS $count compatibility normalization / false match cases")
}
