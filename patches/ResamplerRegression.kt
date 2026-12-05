package app.remix.player
import kotlin.random.Random
import kotlin.system.measureNanoTime
fun main(){
    val rng=Random(125)
    val pairs=listOf(44100 to 16000,48000 to 44100,44100 to 44100,22050 to 44100,8000 to 48000,96000 to 8000,192000 to 16000,384000 to 8000,44100 to 22050,32000 to 16000,48000 to 16000)
    fun checkExact(rate:Int,target:Int,len:Int){
        val a=ArrayList<Int>();val b=ArrayList<Int>()
        val old=OldStemCore.Resampler(rate,target){l,r->a.add(l.toRawBits());a.add(r.toRawBits())}
        val new=StemCore.Resampler(rate,target){l,r->b.add(l.toRawBits());b.add(r.toRawBits())}
        repeat(len){i->val l=when(i%97){0->Float.NaN;1->Float.POSITIVE_INFINITY;else->rng.nextFloat()*2-1};val r=rng.nextFloat()*2-1;old.frame(l,r);new.frame(l,r)}
        old.finish();new.finish();old.finish();new.finish();check(a==b){"Mismatch $rate/$target $len"}
        check(b.size/2==((len.toLong()*target+rate-1)/rate).toInt())
    }
    for((rate,target) in pairs)for(len in listOf(0,1,2,63,128,1000,4411))checkExact(rate,target,len)
    // Same coefficients, independent stream history, concurrent cold/warm use.
    val failures=java.util.concurrent.ConcurrentLinkedQueue<Throwable>()
    val workers=List(4){worker->Thread{try{repeat(12){i->
        val input=FloatArray(500+i){k->kotlin.math.sin((k+worker)*.31).toFloat()}
        val a=ArrayList<Int>();val b=ArrayList<Int>();val rate=if(i%2==0)44100 else 48000
        val old=OldStemCore.Resampler(rate,16000){l,r->a.add(l.toRawBits());a.add(r.toRawBits())}
        val new=StemCore.Resampler(rate,16000){l,r->b.add(l.toRawBits());b.add(r.toRawBits())}
        input.forEach{old.frame(it,-it);new.frame(it,-it)};old.finish();new.finish();check(a==b)
    }}catch(t:Throwable){failures.add(t)}}}
    workers.forEach{it.start()};workers.forEach{it.join()};check(failures.isEmpty()){failures.toString()}
    val signal=FloatArray(44100*3){k->kotlin.math.sin(k*.071).toFloat()}
    fun runOld(frames:Int,repeats:Int):Long{var sum=0.0;val ns=measureNanoTime{repeat(repeats){val r=OldStemCore.Resampler(44100,16000){l,h->sum+=l+h};for(i in 0 until frames)r.frame(signal[i],signal[i]*.3f);r.finish()}};check(sum.isFinite());return ns}
    fun runNew(frames:Int,repeats:Int):Long{var sum=0.0;val ns=measureNanoTime{repeat(repeats){val r=StemCore.Resampler(44100,16000){l,h->sum+=l+h};for(i in 0 until frames)r.frame(signal[i],signal[i]*.3f);r.finish()}};check(sum.isFinite());return ns}
    repeat(4){runOld(44100,2);runNew(44100,2)}
    fun bench(name:String,frames:Int,repeats:Int){val old=LongArray(7);val new=LongArray(7);repeat(7){i->if(i%2==0){old[i]=runOld(frames,repeats);new[i]=runNew(frames,repeats)}else{new[i]=runNew(frames,repeats);old[i]=runOld(frames,repeats)}};old.sort();new.sort();println("$name old=${old[3]/1e6}ms new=${new[3]/1e6}ms speedup=${old[3].toDouble()/new[3]}")}
    bench("120 short windows",1000,120);bench("three 3s clips",signal.size,3)
    println("PASS: 77 exact-output cases, 48 concurrent cases, sample counts, nonfinite isolation and repeat finish")
}
