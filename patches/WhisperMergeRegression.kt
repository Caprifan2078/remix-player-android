package app.remix.player
import kotlin.random.Random
import kotlin.system.measureNanoTime
fun main(){
    val rng=Random(128)
    fun old(windows:List<WhisperSegments.Window>)=windows.map{w->OldWhisperSegments.Window(w.startMs,w.endMs,w.segments.map{s->OldWhisperSegments.Segment(s.startMs,s.endMs,s.text,s.wordStarts)})}
    fun checkEqual(windows:List<WhisperSegments.Window>){
        val before=OldWhisperSegments.merge(old(windows));val after=WhisperSegments.merge(windows)
        check(before.toString()==after.toString()){ "Merged segments differ" }
        check(OldWhisperSegments.lrc(before)==WhisperSegments.lrc(after)){"LRC differs"}
    }
    repeat(800){i->
        val windows=List(rng.nextInt(1,10)){w->
            val start=w*23000L;val end=start+25000
            val segments=List(rng.nextInt(0,35)){j->
                val a=start+rng.nextInt(0,24000);val b=minOf(end,a+rng.nextInt(150,2200));val text=when(j%5){0->"Припев снова здесь";1->"ПОВТОР!";2->"...";else->"слово ${rng.nextInt(0,25)}"}
                val words=if(i%2==0)text.split(' ').indices.map{a+it*30L}else emptyList()
                WhisperSegments.Segment(a,b,text,words)
            }
            WhisperSegments.Window(start,end,segments)
        };checkEqual(windows)
    }
    val dense=List(38){w->val start=w*23000L;WhisperSegments.Window(start,start+25000,List(100){j->val a=start+j*245;WhisperSegments.Segment(a,a+200,"строка ${w*100+j}",listOf(a,a+100))})}
    checkEqual(dense)
    val repeated=dense.map{w->w.copy(segments=w.segments.map{it.copy(text="припев снова")})};checkEqual(repeated)
    val previous=old(dense)
    fun bench(useOld:Boolean)=measureNanoTime{repeat(4){if(useOld)OldWhisperSegments.merge(previous)else WhisperSegments.merge(dense)}}
    repeat(3){bench(true);bench(false)}
    val a=LongArray(7);val b=LongArray(7);repeat(7){i->if(i%2==0){a[i]=bench(true);b[i]=bench(false)}else{b[i]=bench(false);a[i]=bench(true)}};a.sort();b.sort()
    println("Median four 3800-segment merges: old=${a[3]/1e6}ms new=${b[3]/1e6}ms speedup=${a[3].toDouble()/b[3]}")
    println("PASS: 802 old/new comparisons, identical segments and LRC, overlaps and repeated refrains")
}
