package app.remix.player

import org.json.JSONObject
import java.net.URI
import java.net.URLEncoder
import java.net.HttpURLConnection

/** Official Jamendo API. A user-configured client ID is required. */
object JamendoCatalog {
    data class Song(val id:String,val title:String,val artist:String,val album:String,val download:String?,val license:String,val audio:String?=null,val date:String="",val seconds:Long=0,val image:String?=null)
    private val idPattern=Regex("[0-9]{1,20}")
    fun parse(json:String):List<Song>{
        require(json.length<=2*1024*1024)
        val root=JSONObject(json)
        require(root.getJSONObject("headers").optString("status")=="success"){"Каталог вернул ошибку"}
        val a=root.getJSONArray("results")
        return (0 until minOf(a.length(),50)).mapNotNull{i->
            val o=a.optJSONObject(i)?:return@mapNotNull null
            val id=o.optString("id")
            val title=o.optString("name").trim().take(300)
            val artist=o.optString("artist_name").trim().take(300)
            if(!idPattern.matches(id)||title.isBlank()||artist.isBlank())return@mapNotNull null
            val audio=CatalogMediaPolicy.jamendo(o.optString("audio"))
            val download=if(o.optBoolean("audiodownload_allowed",false))CatalogMediaPolicy.jamendo(o.optString("audiodownload"))else null
            Song(id,title,artist,o.optString("album_name").take(300),download,o.optString("license_ccurl").take(300),audio,
                o.optString("releasedate").take(10),o.optLong("duration",0).coerceIn(0,86400),CatalogMediaPolicy.jamendo(o.optString("image")))
        }.distinctBy{it.id}
    }
    fun validClient(client:String)=client.matches(Regex("[a-zA-Z0-9_-]{3,128}"))
    fun search(client:String,query:String)=discover(client,"search",query)
    fun discover(client:String,kind:String,query:String=""):List<Song>{
        require(validClient(client)){"Некорректный Client ID"}
        require(kind in setOf("search","popular","latest","underground","download")&&query.length<=200)
        fun enc(s:String)=URLEncoder.encode(s,"UTF-8")
        val params=when(kind){
            "search"->{require(query.isNotBlank());"&search="+enc(query)}
            "popular"->"&order=popularity_week_desc"
            "latest"->"&order=releasedate_desc"
            "underground"->"&order=popularity_week_desc&datebetween="+java.time.LocalDate.now(java.time.ZoneOffset.UTC).minusDays(30)+"_"+java.time.LocalDate.now(java.time.ZoneOffset.UTC)
            "download"->{require(idPattern.matches(query));"&id="+query}
            else->error("Unsupported mode")
        }
        val url="https://api.jamendo.com/v3.0/tracks/?format=json&limit=50&type=single%20albumtrack&audioformat=mp31&audiodlformat=mp32&imagesize=100&client_id="+enc(client)+params
        val c=URI(url).toURL().openConnection() as HttpURLConnection
        try{
            c.instanceFollowRedirects=false;c.connectTimeout=6000;c.readTimeout=6000
            c.setRequestProperty("User-Agent","RemixPlayer/0.66 (music discovery)")
            require(c.responseCode==200){"HTTP "+c.responseCode}
            val data=c.inputStream.use{input->val out=java.io.ByteArrayOutputStream();val buf=ByteArray(8192);val end=System.nanoTime()+12_000_000_000L;while(true){
                if(Thread.currentThread().isInterrupted)throw InterruptedException()
                if(System.nanoTime()>end)throw java.io.IOException("Время запроса истекло")
                val n=input.read(buf);if(n<0)break;require(out.size()+n<=2*1024*1024);out.write(buf,0,n)
            };out.toString("UTF-8")}
            return parse(data)
        }finally{c.disconnect()}
    }
}
