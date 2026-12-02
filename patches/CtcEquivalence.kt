package app.remix.player
import kotlin.random.Random
import kotlin.system.measureNanoTime
fun main(){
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
