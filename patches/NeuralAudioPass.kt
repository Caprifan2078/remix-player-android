package app.remix.player

/** Try the alternate audio source after a recoverable inference failure.
 * Never swallow cancellation or VM errors; never discard an accepted first pass. */
internal object NeuralAudioPass {
    enum class Event { FIRST_FAILED, SECOND_FAILED }
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException()}
    private fun recoverable(e:Exception){
        if(e is InterruptedException||e is java.util.concurrent.CancellationException)throw e
        if(Thread.currentThread().isInterrupted)throw InterruptedException().apply{initCause(e)}
    }
    fun <T:Any> run(primary:()->T?,alternate:(()->T?)?,sufficient:(T)->Boolean,
                   choose:(T,T)->T,onFailure:(Event)->Unit={}):T?{
        cancelled()
        if(alternate==null){val result=try{primary()}catch(e:Exception){recoverable(e);throw e};cancelled();return result}
        var firstFailure:Exception?=null
        val first=try{primary()}catch(e:Exception){recoverable(e);firstFailure=e;onFailure(Event.FIRST_FAILED);null}
        cancelled()
        if(first!=null){
            val enough=sufficient(first);cancelled()
            if(enough)return first
        }
        val second=try{alternate()}catch(e:Exception){
            recoverable(e)
            if(first==null){firstFailure?.let{if(it!==e)e.addSuppressed(it)};throw e}
            onFailure(Event.SECOND_FAILED);null
        }
        cancelled()
        if(first==null&&second==null&&firstFailure!=null)throw firstFailure
        val result=when{first==null->second;second==null->first;else->choose(first,second)}
        cancelled()
        return result
    }
}
