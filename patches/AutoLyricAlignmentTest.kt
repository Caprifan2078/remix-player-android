package app.remix.player
fun autoAlignmentTest(){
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
    println("PASS: exact measured alignment, Russian spelling, repeats, ambiguity rejection, missing words, duration bounds and 1000 scaled timelines")
}
