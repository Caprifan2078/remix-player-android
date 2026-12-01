package app.remix.player

import java.net.URI
import java.util.Locale

/** Network policy for source-owned audio endpoints. Never promote a stream URL to a download. */
internal object CatalogMediaPolicy {
    private val id=Regex("[A-Za-z0-9]{1,64}")
    fun validHttps(raw:String):URI? {
        if(raw.length !in 1..4096)return null
        val u=runCatching{URI(raw)}.getOrNull()?:return null
        return u.takeIf{it.scheme.equals("https",true)&&it.host!=null&&it.userInfo==null&&it.fragment==null&&it.port in listOf(-1,443)}
    }
    fun jamendo(raw:String):String?{
        val host=validHttps(raw)?.host?.lowercase(Locale.ROOT)?:return null
        return raw.takeIf{host=="jamendo.com"||host.endsWith(".jamendo.com")}
    }
    fun audiusStream(trackId:String,allowed:Boolean):String?=if(allowed&&id.matches(trackId))"https://api.audius.co/v1/tracks/"+trackId+"/stream" else null
    fun redirect(source:String,from:String,location:String):String?{
        val previous=validHttps(from)?:return null
        val next=runCatching{previous.resolve(location).toString()}.getOrNull()?:return null
        val host=validHttps(next)?.host?.lowercase(Locale.ROOT)?:return null
        return when(source){
            "Jamendo"->jamendo(next)
            // Audius operates a distributed network. Only follow explicitly trusted
            // domains here. Unknown nodes remain available via the official page.
            "Audius"->next.takeIf{host=="audius.co"||host.endsWith(".audius.co")||host=="audius.org"||host.endsWith(".audius.org")||host=="audius.network"||host.endsWith(".audius.network")}
            else->null
        }
    }
}
