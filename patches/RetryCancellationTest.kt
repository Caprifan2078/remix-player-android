package app.remix.player

fun main(){
    var failed=0
    repeat(10000){i->
        val worker=Thread.currentThread()
        fun expectCancellation(block:()->Any?){
            try{if(runCatching(block).exceptionOrNull() !is InterruptedException)failed++}
            finally{Thread.interrupted()}
        }
        expectCancellation{CtcRetry.refine(i,{i+1}){a,b->worker.interrupt();a+b}}
        expectCancellation{CtcRetry.refine(i,{worker.interrupt();throw java.io.IOException("cancelled read")}){a,b->a+b}}
        expectCancellation{CtcRetry.refine(i,{i+1}){_,_->worker.interrupt();throw java.io.IOException("cancelled merge")}}
        check(CtcRetry.refine(i,{i+1}){a,b->a+b}.value==2*i+1)
        val fallback=CtcRetry.refine(i,{throw java.io.IOException("ordinary failure")}){a,b->a+b}
        check(fallback.value==i&&fallback.alternateFailed)
    }
    check(failed==0){"$failed cancellation cases failed"}
    println("PASS: 30000 cancellation boundaries and 20000 normal/fallback checks")
}
