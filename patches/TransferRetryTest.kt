package app.remix.player
import java.io.IOException
import java.net.*
import javax.net.ssl.SSLException
fun main(){
    val transient=listOf<Exception>(UnknownHostException(),SocketTimeoutException(),ConnectException(),ModelTransferRetry.Truncated())+(listOf(408,429,500,502,503,504).map{ModelTransferRetry.HttpFailure(it)})
    val fatal=listOf<Exception>(IllegalArgumentException("SHA-256"),IOException("disk full"),SSLException("TLS"),SecurityException())+(listOf(400,401,403,404,416,501).map{ModelTransferRetry.HttpFailure(it)})
    repeat(1000){
        for(e in transient){var attempts=0;val retries=mutableListOf<Int>();val waits=mutableListOf<Long>();val r=ModelTransferRetry.run({retries.add(it)},{waits.add(it)}){if(++attempts<3)throw e;42};check(r==42&&attempts==3&&retries==listOf(1,2)&&waits==listOf(2000L,5000L))}
        for(e in fatal){var attempts=0;val r=runCatching{ModelTransferRetry.run({error("no retry")},{error("no wait")}){attempts++;throw e}};check(r.exceptionOrNull()===e&&attempts==1)}
    }
    var attempts=0;val e=SocketTimeoutException();check(runCatching{ModelTransferRetry.run({}, {}){attempts++;throw e}}.exceptionOrNull()===e&&attempts==3)
    try{Thread.currentThread().interrupt();check(runCatching{ModelTransferRetry.run({}, {}){error("must not run")}}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    try{check(runCatching{ModelTransferRetry.run({}, {throw InterruptedException()}){throw e}}.exceptionOrNull() is InterruptedException);check(Thread.currentThread().isInterrupted)}finally{Thread.interrupted()}
    try{check(runCatching{ModelTransferRetry.run({}, {}){Thread.currentThread().interrupt();throw e}}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    println("PASS: 20000 retry classifications; bounded attempts, backoff, permanent errors and cancellation")
}
