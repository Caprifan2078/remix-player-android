package app.remix.player
import kotlin.random.Random

fun main(){
    fun segment(a:Long,b:Long,text:String,vararg starts:Long)=WhisperSegments.Segment(a,b,text,starts.toList())
    fun windows(a:WhisperSegments.Segment,b:WhisperSegments.Segment,vararg extra:WhisperSegments.Segment)=listOf(WhisperSegments.Window(0,25000,listOf(a)),WhisperSegments.Window(23000,48000,listOf(b)+extra))
    fun merge(a:WhisperSegments.Segment,b:WhisperSegments.Segment,vararg extra:WhisperSegments.Segment)=WhisperSegments.merge(windows(a,b,*extra))
    fun baseline(ws:List<WhisperSegments.Window>)=PreviousWhisperSegments.merge(ws.map{w->PreviousWhisperSegments.Window(w.startMs,w.endMs,w.segments.map{s->PreviousWhisperSegments.Segment(s.startMs,s.endMs,s.text,s.wordStarts)})}).map{WhisperSegments.Segment(it.startMs,it.endMs,it.text,it.wordStarts)}
    val a=segment(22100,24200,"ветер снова тихо",22100,23100,23400)
    val b=segment(23000,24800,"снова тихо поёт",23100,23400,24300)
    val result=merge(a,b)
    check(result.map{it.text}==listOf(a.text,"поёт")){"Unique timed suffix lost: $result"}
    check(result.last().startMs==24300L&&result.last().wordStarts==listOf(24300L))
    check(WhisperSegments.lrc(result).endsWith("[00:24.300]<00:24.300>поёт"))
    val rng=Random(175)
    repeat(2000){i->
        val d=rng.nextLong(0,80)
        val prior=segment(22000+d,24100+d,"one два тихо",22000+d,23050+d,23400+d)
        val fresh=segment(23000,24800,"два тихо tail$i",23050+d,23400+d,24300+d)
        val expected=fresh.copy(startMs=24300+d,text="tail$i",wordStarts=listOf(24300+d))
        check(merge(prior,fresh)==listOf(prior,expected))
        for (blocked in listOf(fresh.copy(wordStarts=emptyList()),fresh.copy(text="нет тихо tail$i"),fresh.copy(wordStarts=listOf(23050+d,23700+d,24300+d)),fresh.copy(wordStarts=listOf(23050+d,23400+d,24000+d)),fresh.copy(text="тихо tail$i",wordStarts=listOf(23400+d,24300+d)))){
            val ws=windows(prior,blocked)
            check(WhisperSegments.merge(ws)==baseline(ws)){"Changed ambiguous case $i: $blocked"}
        }
        val collision=segment(24300+d,25000,"other phrase",24300+d,24600+d)
        val ws=windows(prior,fresh,collision)
        check(WhisperSegments.merge(ws)==baseline(ws)){"overlapping suffix replaced accepted cue"}
    }
    val texts=listOf("и снова","Война и мир","мир и тишина","and then","и снова мир","снова мир","тест"," ","!!!")
    repeat(1000){
        val stride=rng.nextInt(3000,26000);val length=rng.nextInt(stride+1,30001);val count=rng.nextInt(1,minOf(40,1+(900100-length)/stride))
        val ws=(0 until count).map{i->val st=i.toLong()*stride;val end=st+length
            WhisperSegments.Window(st,end,List(rng.nextInt(0,55)){
                val start=st+rng.nextLong(0,length.toLong());val endMs=rng.nextLong(start+1,end+1);val text=texts.random(rng)
                val n=Regex("\\S+").findAll(text).count();val times=if(n>0&&endMs-start>=n&&rng.nextBoolean()) List(n){j->start+(endMs-start)*j/n}else emptyList()
                WhisperSegments.Segment(start,endMs,text,times)
            })}
        check(WhisperSegments.merge(ws)==baseline(ws)){"Unexpected random regression"}
    }
    Thread.currentThread().interrupt()
    try{check(runCatching{merge(a,b)}.exceptionOrNull() is InterruptedException);check(Thread.currentThread().isInterrupted)}finally{Thread.interrupted()}
    println("PASS: 2000 recovered suffixes, 12000 ambiguous/collision guards, 1000 randomized unchanged cases, cancellation")
}
