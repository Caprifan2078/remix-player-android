package app.remix.player
import java.io.IOException
import java.util.concurrent.CancellationException
fun main(){
    cancellationBoundaries()
    var fastFallbackCalls=0
    fun fast(primary:()->Int?,alternate:()->Int?)=NeuralAudioPass.run(primary,alternate,{true},::maxOf)
    check(fast({1},{fastFallbackCalls++;2})==1 && fastFallbackCalls==0)
    check(fast({throw IOException("broken stem")},{fastFallbackCalls++;2})==2 && fastFallbackCalls==1)
    check(fast({null},{fastFallbackCalls++;3})==3 && fastFallbackCalls==2)
    check(runCatching{fast({throw InterruptedException()},{error("must not retry cancellation")})}.exceptionOrNull() is InterruptedException)
    fun fail():Int?=throw IOException("decode failed")
    fun run(a:()->Int?,b:(()->Int?)?,events:MutableList<NeuralAudioPass.Event> = mutableListOf()):Int? =
        NeuralAudioPass.run(a,b,{it>=100},::maxOf){events.add(it)}
    repeat(2000){i->
        val first=i%99+1;val second=first+1;val events=mutableListOf<NeuralAudioPass.Event>()
        check(run(::fail,{second},events)==second&&events==listOf(NeuralAudioPass.Event.FIRST_FAILED))
        events.clear();check(run({first},::fail,events)==first&&events==listOf(NeuralAudioPass.Event.SECOND_FAILED))
        check(run({first},{second})==second)
        check(run({first},{null})==first)
        check(run({null},{second})==second)
        check(run({100},{error("unneeded alternate")})==100)
        check(run({null},{null})==null)
        check(run({first},null)==first)
        check(runCatching{run(::fail,::fail)}.exceptionOrNull()?.suppressed?.size==1)
        check(runCatching{run({first},{throw InterruptedException()})}.exceptionOrNull() is InterruptedException)
        check(runCatching{run({throw CancellationException()},{error("must not run")})}.exceptionOrNull() is CancellationException)
        check(runCatching{run({first},{throw OutOfMemoryError()})}.exceptionOrNull() is OutOfMemoryError)
    }
    try{Thread.currentThread().interrupt();check(runCatching{run({error("must not run")},{error("must not run")})}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    try{check(runCatching{run({1},{Thread.currentThread().interrupt();2})}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    println("PASS: 24000 checks in 2000 cycles; failed vocals, failed mix, no unnecessary retry, cancellation and fatal errors")
}

private fun cancellationBoundaries(){
    fun cancelled(block:()->Unit){
        try{check(runCatching(block).exceptionOrNull() is InterruptedException)}
        finally{Thread.interrupted()}
    }
    cancelled{NeuralAudioPass.run({1},{2},{Thread.currentThread().interrupt();true},::maxOf)}
    var called=false
    cancelled{NeuralAudioPass.run({1},{called=true;2},{Thread.currentThread().interrupt();false},::maxOf)}
    check(!called)
    cancelled{NeuralAudioPass.run({1},{2},{false},{a,b->Thread.currentThread().interrupt();maxOf(a,b)})}
    cancelled{NeuralAudioPass.run<Int>({Thread.currentThread().interrupt();throw IOException("decode")},{error("alternate")},{false},::maxOf)}
    val failure=IOException("decode")
    check(runCatching{NeuralAudioPass.run<Int>({throw failure},{null},{false},::maxOf)}.exceptionOrNull()===failure)
    cancelled{NeuralAudioPass.run<Int>({Thread.currentThread().interrupt();throw IOException("decode")},null,{false},::maxOf)}
    repeat(10000){i->
        val a=i%99+1;val b=a+1;val e=IOException("decode")
        fun run(x:()->Int?,y:(()->Int?)?)=NeuralAudioPass.run(x,y,{it>=100},::maxOf)
        check(run({a},{b})==b);check(run({throw e},{b})==b);check(run({a},{throw e})==a)
        check(run({a},{null})==a);check(run({null},{null})==null);check(run({100},{error("unneeded")})==100)
        check(runCatching{run({throw e},{throw IOException("second")})}.exceptionOrNull()?.suppressed?.single()===e)
    }
    println("PASS: six cancellation/failure boundaries and 10000 fallback cycles")
}
