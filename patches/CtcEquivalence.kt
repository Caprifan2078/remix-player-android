package app.remix.player
import kotlin.random.Random
import kotlin.system.measureNanoTime
fun main(){
    narrowBandBoundaries()
    val rng=Random(126)
    fun signature(a:Any?)=a.toString()
    var cases=0
    repeat(2200){i->
        val words=List(rng.nextInt(1,28)){IntArray(rng.nextInt(1,8)){rng.nextInt(5,39)}}
        val t=if(i%3==0)rng.nextInt(1,100) else rng.nextInt(100,750)
        val x=Array(t){FloatArray(39){if(i%5==0)0f else rng.nextInt(-8,9).toFloat()}}
        val a=OldCtcAcousticAlignment.align(x,words);val b=CtcAcousticAlignment.align(x,words)
        check(signature(a)==signature(b)){"align case $i: $a != $b"}
        check(signature(OldCtcAcousticAlignment.propose(x,words))==signature(CtcAcousticAlignment.propose(x,words))){"propose case $i"}
        cases++
    }
    val words=List(35){w->IntArray(6){5+(w*3+it*7)%34}}
    val x=Array(400){FloatArray(39){rng.nextFloat()*4-2}}
    fun bench(old:Boolean):Long=measureNanoTime{repeat(30){if(old)OldCtcAcousticAlignment.propose(x,words)else CtcAcousticAlignment.propose(x,words)}}
    repeat(3){bench(true);bench(false)}
    val a=LongArray(7);val b=LongArray(7);repeat(7){i->if(i%2==0){a[i]=bench(true);b[i]=bench(false)}else{b[i]=bench(false);a[i]=bench(true)}};a.sort();b.sort()
    println("Median low-support candidate batch 30: old=${a[3]/1e6}ms new=${b[3]/1e6}ms speedup=${a[3].toDouble()/b[3]}")
    val huge=listOf(IntArray(1601){5});check(CtcAcousticAlignment.align(x,huge)==null)
    try{Thread.currentThread().interrupt();check(runCatching{CtcAcousticAlignment.align(x,words)}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    println("PASS $cases comparisons of both align and propose, ties, impossible paths, oversized text and cancellation")
}

private fun narrowBandBoundaries(){
    val r=Random(1681)
    fun same(a:OldCtcAcousticAlignment.Result?,b:CtcAcousticAlignment.Result?):Boolean =
        if(a==null||b==null)a==null&&b==null else a.support.toRawBits()==b.support.toRawBits()&&a.words.size==b.words.size&&a.words.zip(b.words).all{(x,y)->x.start==y.start&&x.end==y.end&&x.support.toRawBits()==y.support.toRawBits()}
    repeat(1000){i->
        val v=r.nextInt(3,33);val blank=r.nextInt(v);val delim=(blank+1+r.nextInt(v-1))%v
        val tokens=(0 until v).filter{it!=blank&&it!=delim}
        val words=List(r.nextInt(1,20)){IntArray(r.nextInt(1,8)){tokens.random(r)}}
        val target=words.flatMapIndexed{j,w->(if(j==0)emptyList()else listOf(delim))+w.toList()}
        val min=target.size+target.zipWithNext().count{it.first==it.second}
        val t=(min+(i%11)-3).coerceAtLeast(1)
        val frames=Array(t){FloatArray(v){if(i%3==0)0f else r.nextInt(-3,4).toFloat()}}
        check(same(OldCtcAcousticAlignment.align(frames,words,blank,delim),CtcAcousticAlignment.align(frames,words,blank,delim))){"edge $i"}
    }
    println("PASS 1000 custom blank/delimiter and minimum-length boundary comparisons")
}
