package app.remix.player

/** Keep already accepted lines if a non-fatal alternate pass fails.
 * Cancellation and memory errors always propagate: never save a cancelled result. */
internal object CtcRetry {
    data class Outcome<T>(val value:T?,val alternateFailed:Boolean)
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException()}
    private fun propagateCancellation(e:Exception){
        if(e is InterruptedException||e is java.util.concurrent.CancellationException)throw e
        if(Thread.currentThread().isInterrupted)throw InterruptedException().apply{initCause(e)}
    }
    fun <T> refine(first:T?,alternate:()->T?,merge:(T,T)->T):Outcome<T>{
        cancelled()
        val next=try{alternate()}catch(e:Exception){
            propagateCancellation(e)
            if(first==null)throw e
            cancelled()
            return Outcome(first,true)
        }
        cancelled()
        val result=try{when{first==null->next;next==null->first;else->merge(first,next)}}catch(e:Exception){propagateCancellation(e);throw e}
        cancelled()
        return Outcome(result,false)
    }
}
