package app.remix.player

import java.io.EOFException
import java.io.IOException
import java.net.ConnectException
import java.net.SocketException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

/** Restart a private temporary download only for bounded, transient failures.
 * Never retry integrity, authorization, TLS, disk or cancellation errors. */
internal object ModelTransferRetry {
    class HttpFailure(val code:Int,val retryAfter:String?=null):IOException("HTTP $code")
    class Truncated:EOFException("Загрузка не завершена")
    // Restrict recovery to HTTP response-body reads, never local file writes.
    internal fun <T> readNetwork(block:()->T):T {
        try{return block()}
        catch(e:EOFException){cancelled();throw Truncated().apply{initCause(e)}}
        catch(e:SocketException){cancelled();throw Truncated().apply{initCause(e)}}
    }
    private val transientCodes=setOf(408,429,500,502,503,504)
    private fun retryable(e:Exception)=when(e){
        is HttpFailure->e.code in transientCodes
        is UnknownHostException,is SocketTimeoutException,is ConnectException,is Truncated->true
        else->false
    }
    /** Return a bounded pause, or null when the server asks us to wait longer
     * than an interactive operation permits. Never retry earlier than requested. */
    internal fun delay(e:Exception,attempt:Int,nowMillis:Long=System.currentTimeMillis()):Long? {
        val fallback=if(attempt==0)2000L else 5000L
        if(e !is HttpFailure||e.retryAfter.isNullOrBlank())return fallback
        val raw=e.retryAfter.trim()
        if(raw.length>128)return null
        val wait=if(raw.all{it in '0'..'9'}){
            val seconds=raw.toLongOrNull()?:return null
            if(seconds>30L)return null
            seconds*1000L
        }else{
            val target=try{java.time.ZonedDateTime.parse(raw,java.time.format.DateTimeFormatter.RFC_1123_DATE_TIME).toInstant().toEpochMilli()}
                catch(_:Exception){return null}
            if(target<=nowMillis)0L else {
                val delta=try{Math.subtractExact(target,nowMillis)}catch(_:ArithmeticException){return null}
                if(delta>30000L)return null
                delta
            }
        }
        return maxOf(fallback,wait)
    }
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException("Отменено")}
    fun <T> run(onRetry:(Int)->Unit={},pause:(Long)->Unit={Thread.sleep(it)},block:()->T):T {
        for(attempt in 0..2){
            cancelled()
            try{val result=block();cancelled();return result}catch(e:Exception){
                if(e is InterruptedException){Thread.currentThread().interrupt();throw e}
                cancelled()
                if(attempt==2||!retryable(e))throw e
                val delayMillis=delay(e,attempt)?:throw e
                onRetry(attempt+1)
                cancelled()
                try{pause(delayMillis)}catch(cancel:InterruptedException){Thread.currentThread().interrupt();throw cancel}
            }
        }
        error("Unreachable retry state")
    }
}
