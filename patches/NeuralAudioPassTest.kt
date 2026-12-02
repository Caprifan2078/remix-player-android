package app.remix.player
import java.io.IOException
import java.util.concurrent.CancellationException
fun main(){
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
