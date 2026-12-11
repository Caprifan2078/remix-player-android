package app.remix.player

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import org.json.JSONObject

/** Explicit alternate provider: plain text only, always subject to user review. */
internal object ExtraLyrics {
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException("Поиск отменён")}
    private fun part(s:String)=URLEncoder.encode(s.trim().take(200),"UTF-8").replace("+","%20")
    internal fun url(artist:String,title:String):URL {
        require(artist.isNotBlank()&&title.isNotBlank())
        return URL("https://api.lyrics.ovh/v1/"+part(artist)+"/"+part(title))
    }
    fun lookup(artist:String,title:String,transport:(URL)->String?=::request):String? {
        cancelled();val body=transport(url(artist,title))?:return null;cancelled()
        if(body.length>262144)throw IOException("Ответ слишком большой")
        val json=try{JSONObject(body)}catch(e:Exception){throw IOException("Некорректный ответ источника",e)}
        if(json.isNull("lyrics"))return null
        val raw=json.optString("lyrics","").trim()
        cancelled()
        if(raw.isBlank()||raw.length>200000||raw.indexOf('\u0000')>=0||Regex("\\[\\d{1,3}:\\d{2}(?:[.:]\\d{1,3})?]").containsMatchIn(raw))return null
        return raw
    }
    /** At most two explicitly requested spellings; never keep searching after a match. */
    fun lookupFirst(candidates:List<Pair<String,String>>,transport:(URL)->String?=::request):String? {
        for((artist,title) in candidates.distinct().take(2)){
            cancelled()
            val result=lookup(artist,title,transport)
            if(result!=null)return result
        }
        return null
    }
    private fun request(url:URL):String? {
        cancelled();val c=url.openConnection() as HttpURLConnection
        try {
            c.connectTimeout=5000;c.readTimeout=5000;c.instanceFollowRedirects=false
            c.setRequestProperty("User-Agent","RemixPlayer/0.66 (https://github.com/Caprifan2078/remix-player-android)")
            c.setRequestProperty("Accept","application/json")
            val code=c.responseCode;cancelled();if(code==404)return null
            if(code!=200)throw IOException("Источник: HTTP $code")
            return c.inputStream.use{input->
                val out=java.io.ByteArrayOutputStream();val b=ByteArray(8192);var total=0
                while(true){cancelled();val n=input.read(b);if(n<0)break;total+=n;if(total>262144)throw IOException("Ответ слишком большой");out.write(b,0,n)}
                cancelled();out.toString("UTF-8")
            }
        }finally{c.disconnect()}
    }
}
