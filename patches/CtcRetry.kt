package app.remix.player

/** Keep already accepted lines if a non-fatal alternate pass fails.
 * Cancellation and memory errors always propagate: never save a cancelled result. */
internal object CtcRetry {
    data class Outcome<T>(val value:T?,val alternateFailed:Boolean)
    fun <T> refine(first:T?,alternate:()->T?,merge:(T,T)->T):Outcome<T>{
        if(Thread.currentThread().isInterrupted)throw InterruptedException()
        val next=try{alternate()}catch(e:Exception){
            if(e is InterruptedException||e is java.util.concurrent.CancellationException||Thread.currentThread().isInterrupted)throw e
            if(first==null)throw e
            return Outcome(first,true)
        }
        if(Thread.currentThread().isInterrupted)throw InterruptedException()
        return Outcome(when{first==null->next;next==null->first;else->merge(first,next)},false)
    }
}
