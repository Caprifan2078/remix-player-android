package app.remix.player

import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.io.IOException
import org.json.JSONObject

/** Public Apple store metadata and promotional chart links only.
 * Never retrieve, cache or download Apple's preview audio. */
internal object StoreCatalog {
    data class Song(val id:String,val title:String,val artist:String,val ms:Long,val date:String,val album:String,val url:String)
    val countries=listOf("US","PL","GB","DE","RU")
    private val safeId=Regex("[0-9]{1,20}")
    private fun safeStoreLink(raw:String):String?{
        val u=runCatching{java.net.URI(raw)}.getOrNull()?:return null
        return raw.takeIf{u.scheme=="https"&&u.host in setOf("music.apple.com","itunes.apple.com")&&u.userInfo==null&&u.port in listOf(-1,443)&&raw.length<=2048}
    }
    fun parseSearch(raw:String):List<Song>{
        require(raw.length<=2_097_152)
        val arr=JSONObject(raw).optJSONArray("results")?:return emptyList()
        return (0 until minOf(arr.length(),40)).mapNotNull{i->
            val o=arr.optJSONObject(i)?:return@mapNotNull null
            if(o.optString("kind")!="song")return@mapNotNull null
            val id=o.optString("trackId");val title=o.optString("trackName").trim().take(300);val artist=o.optString("artistName").trim().take(300)
            val url=safeStoreLink(o.optString("trackViewUrl"))?:return@mapNotNull null
            if(!safeId.matches(id)||title.isBlank()||artist.isBlank())return@mapNotNull null
            Song(id,title,artist,o.optLong("trackTimeMillis").coerceIn(0,86_400_000),o.optString("releaseDate").take(10),o.optString("collectionName").take(300),url)
        }.distinctBy{it.id}
    }
    fun parseChart(raw:String):List<Song>{
        require(raw.length<=2_097_152)
        val arr=JSONObject(raw).optJSONObject("feed")?.optJSONArray("results")?:return emptyList()
        return (0 until minOf(arr.length(),50)).mapNotNull{i->
            val o=arr.optJSONObject(i)?:return@mapNotNull null
            val id=o.optString("id");val title=o.optString("name").trim().take(300);val artist=o.optString("artistName").trim().take(300)
            val url=safeStoreLink(o.optString("url"))?:return@mapNotNull null
            if(!safeId.matches(id)||title.isBlank()||artist.isBlank())return@mapNotNull null
            Song(id,title,artist,0,o.optString("releaseDate").take(10),"",url)
        }.distinctBy{it.id}
    }
    private fun get(url:String):String{
        val c=URL(url).openConnection() as HttpURLConnection
        try{
            c.connectTimeout=6000;c.readTimeout=6000;c.instanceFollowRedirects=false
            c.setRequestProperty("Accept","application/json")
            c.setRequestProperty("User-Agent","RemixPlayer/0.66 (music discovery)")
            if(c.responseCode!=200)throw IOException("Apple: HTTP "+c.responseCode)
            return c.inputStream.use{input->val out=java.io.ByteArrayOutputStream();val b=ByteArray(8192);val deadline=System.nanoTime()+12_000_000_000L;while(true){
                if(Thread.currentThread().isInterrupted)throw InterruptedException()
                if(System.nanoTime()>deadline)throw IOException("Время запроса истекло")
                val n=input.read(b);if(n<0)break;if(out.size()+n>2_097_152)throw IOException("Ответ слишком большой");out.write(b,0,n)
            };out.toString("UTF-8")}
        }finally{c.disconnect()}
    }
    private var last=0L
    @Synchronized fun search(term:String,country:String):List<Song>{
        require(country in countries&&term.isNotBlank()&&term.length<=200)
        val elapsed=System.nanoTime()/1_000_000L-last
        if(elapsed in 0..2999)Thread.sleep(3000-elapsed)
        last=System.nanoTime()/1_000_000L
        return parseSearch(get("https://itunes.apple.com/search?media=music&entity=song&limit=40&country="+country+"&term="+URLEncoder.encode(term,"UTF-8")))
    }
    fun chart(country:String):List<Song>{
        require(country in countries)
        return parseChart(get("https://rss.marketingtools.apple.com/api/v2/"+country.lowercase(java.util.Locale.ROOT)+"/music/most-played/25/songs.json"))
    }
}
