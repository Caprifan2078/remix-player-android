package app.remix.player

import java.io.IOException
import java.net.URI
import java.net.URLDecoder

/** One alternate provider after a blocked/empty primary result. Do not hammer a 429 endpoint. */
internal class FragmentWebPolicy(private val now:()->Long={System.nanoTime()/1_000_000L}){
    class RateLimited:IOException("Поисковый сервис ограничил запросы")
    @Volatile private var retryAt=Long.MIN_VALUE
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException("Поиск отменён")}
    fun <T> search(primary:()->List<T>,alternate:()->List<T>):List<T>{
        cancelled();var failure:IOException?=null
        if(now()>=retryAt){
            try{val rows=primary();cancelled();if(rows.isNotEmpty())return rows}
            catch(e:IOException){cancelled();failure=e;if(e is RateLimited)retryAt=now()+60_000L}
        }else failure=RateLimited()
        cancelled()
        return try{alternate().also{cancelled();if(it.isEmpty())failure?.let{e->throw e}}}catch(e:IOException){cancelled();failure?.let{if(it!==e)e.addSuppressed(it)};throw e}
    }
    companion object{
        /** Unwrap only a known provider redirect, never execute a redirect URL. */
        fun destination(raw:String):URI?=runCatching{
            fun https(s:String):URI{val u=URI(s);require(u.scheme=="https"&&!u.host.isNullOrBlank()&&u.userInfo==null&&u.port in listOf(-1,443));return u}
            var u=https(raw)
            if(u.host.lowercase() in setOf("duckduckgo.com","html.duckduckgo.com")&&u.path=="/l/"){
                val targets=u.rawQuery.orEmpty().split('&').filter{it.startsWith("uddg=")}
                require(targets.size==1);val decoded=URLDecoder.decode(targets.single().substringAfter('='),"UTF-8");require(decoded.length<=4096);u=https(decoded)
                require(!(u.host.lowercase() in setOf("duckduckgo.com","html.duckduckgo.com")&&u.path=="/l/"))
            }
            u
        }.getOrNull()
    }
}
