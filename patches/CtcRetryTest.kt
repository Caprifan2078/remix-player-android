package app.remix.player

fun main(){
    fun merge(a:List<Int>,b:List<Int>)=a+b
    val first=listOf(1,2)
    check(CtcRetry.refine(first,{listOf(3)},::merge).value==listOf(1,2,3))
    check(CtcRetry.refine(first,{null},::merge).value==first)
    check(CtcRetry.refine(null,{listOf(3)},::merge).value==listOf(3))
    check(CtcRetry.refine(null,{null},::merge).value==null)
    repeat(2000){i->
        val accepted=listOf(i,i+1)
        val actual=CtcRetry.refine(accepted,{throw java.io.IOException("alternate failed")},::merge)
        check(actual.value===accepted&&actual.alternateFailed)
        check(runCatching{CtcRetry.refine(accepted,{throw InterruptedException()},::merge)}.exceptionOrNull() is InterruptedException)
        check(runCatching{CtcRetry.refine(accepted,{throw java.util.concurrent.CancellationException()},::merge)}.exceptionOrNull() is java.util.concurrent.CancellationException)
    }
    check(runCatching{CtcRetry.refine<List<Int>>(null,{throw java.io.IOException()},::merge)}.exceptionOrNull() is java.io.IOException)
    check(runCatching{CtcRetry.refine(first,{throw OutOfMemoryError()},::merge)}.exceptionOrNull() is OutOfMemoryError)
    try{
        Thread.currentThread().interrupt()
        check(runCatching{CtcRetry.refine(first,{error("must not run")},::merge)}.exceptionOrNull() is InterruptedException)
    }finally{Thread.interrupted()}
    println("PASS: 6000 alternate-pass failure/cancellation scenarios, no lost accepted timings, fatal error propagation")
}
