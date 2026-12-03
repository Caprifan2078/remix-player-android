package app.remix.player

import java.io.EOFException
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

/** Restart a private temporary download only for bounded, transient failures.
 * Never retry integrity, authorization, TLS, disk or cancellation errors. */
internal object ModelTransferRetry {
    class HttpFailure(val code:Int):IOException("HTTP $code")
    class Truncated:EOFException("Загрузка не завершена")
    private val transientCodes=setOf(408,429,500,502,503,504)
    private fun retryable(e:Exception)=when(e){
        is HttpFailure->e.code in transientCodes
        is UnknownHostException,is SocketTimeoutException,is ConnectException,is Truncated->true
        else->false
    }
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException("Отменено")}
    fun <T> run(onRetry:(Int)->Unit={},pause:(Long)->Unit={Thread.sleep(it)},block:()->T):T {
        for(attempt in 0..2){
            cancelled()
            try{val result=block();cancelled();return result}catch(e:Exception){
                if(e is InterruptedException){Thread.currentThread().interrupt();throw e}
                cancelled()
                if(attempt==2||!retryable(e))throw e
                onRetry(attempt+1)
                cancelled()
                try{pause(if(attempt==0)2000L else 5000L)}catch(cancel:InterruptedException){Thread.currentThread().interrupt();throw cancel}
            }
        }
        error("Unreachable retry state")
    }
}
