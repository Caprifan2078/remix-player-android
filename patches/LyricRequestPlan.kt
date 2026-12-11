package app.remix.player

import java.io.IOException
import java.net.UnknownHostException
import javax.net.ssl.SSLException

/** Shared search budget; retain successful pages without treating an incomplete search as proof. */
internal object LyricRequestPlan {
    /** Process-wide cooldown after 429. Never retry before the server deadline. */
    class Cooldown(private val monotonic:()->Long={System.nanoTime()/1_000_000L}){
        private var blockedUntil=Long.MIN_VALUE
        @Synchronized fun blocked():Boolean=monotonic()<blockedUntil
        @Synchronized fun reject(retryAfter:String?,wallNow:Long=System.currentTimeMillis()){
            val raw=retryAfter?.trim().orEmpty()
            val delay=when {
                raw.isEmpty()->60_000L
                raw.all{it in '0'..'9'}->{val seconds=raw.toLongOrNull()?:Long.MAX_VALUE;if(seconds>Long.MAX_VALUE/1000)Long.MAX_VALUE else seconds*1000}
                else->try{
                    val deadline=java.time.ZonedDateTime.parse(raw,java.time.format.DateTimeFormatter.RFC_1123_DATE_TIME).toInstant().toEpochMilli()
                    if(deadline<=wallNow)0L else Math.subtractExact(deadline,wallNow)
                }catch(_:Exception){60_000L}
            }
            val withMargin=if(delay>Long.MAX_VALUE-250L)Long.MAX_VALUE else delay+250L
            val now=monotonic()
            val next=if(now>Long.MAX_VALUE-withMargin)Long.MAX_VALUE else now+withMargin
            blockedUntil=maxOf(blockedUntil,next)
        }
    }
    private val cooldown=Cooldown()
    fun checkCooldown(){if(cooldown.blocked())throw HttpFailure(429)}
    fun rememberRateLimit(retryAfter:String?){cooldown.reject(retryAfter)}
    class Deadline:IOException("Время поиска истекло")
    class HttpFailure(val status:Int):IOException("LRCLIB: HTTP $status")
    class Budget(private val cancelled:()->Boolean={false},private val now:()->Long={System.nanoTime()/1_000_000L},maxMillis:Long=18_000L){
        private val end=now()+maxMillis
        fun remaining():Int{
            if(cancelled()||Thread.currentThread().isInterrupted)throw InterruptedException("Поиск отменён")
            val left=end-now()
            if(left<=0)throw Deadline()
            return left.coerceAtMost(7000L).toInt()
        }
    }
    data class Batch<T>(val rows:List<T>,val incomplete:Boolean)
    fun terminal(e:IOException):Boolean=e is Deadline||e is UnknownHostException||e is SSLException||(e is HttpFailure&&e.status in 400..499)
    fun <T> collect(paths:List<String>,budget:Budget,seed:List<T> = emptyList(),priorFailure:IOException?=null,load:(String,Budget)->List<T>,stop:(List<T>)->Boolean):Batch<T>{
        val all=LinkedHashSet<T>();all.addAll(seed.take(60))
        var failure=priorFailure
        var consecutive=if(priorFailure==null)0 else 1
        val distinctPaths=paths.distinct()
        val unique=distinctPaths.take(6)
        // Every exit, including a seed-only search and a stop callback, must
        // honour cancellation. Expiry preserves valid partial rows, not certainty.
        fun finish(incomplete:Boolean):Batch<T>{
            try{budget.remaining()}catch(expired:Deadline){failure=expired}
            failure?.let{if(all.isEmpty())throw it}
            return Batch(all.toList(),incomplete||failure!=null||all.size>=60)
        }
        if(all.size>=60||priorFailure!=null&&terminal(priorFailure))return finish(true)
        for(path in unique){
            try{
                budget.remaining()
                val page=load(path,budget)
                // Reject cancellation before publishing any returned page.
                budget.remaining()
                for(row in page){if(all.size>=60)break;all.add(row)}
                consecutive=0
                val rows=all.toList()
                if(stop(rows)||all.size>=60)return finish(false)
            }catch(e:IOException){
                // A cancelled HTTP request may surface as an IOException. Recheck the
                // shared cancellation/deadline state before any partial results escape.
                try{budget.remaining()}catch(expired:Deadline){failure=expired;break}
                failure=e;consecutive++
                if(terminal(e)||consecutive>=2)break
            }
        }
        return finish(distinctPaths.size>unique.size)
    }
}
