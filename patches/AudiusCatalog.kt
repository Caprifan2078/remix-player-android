package app.remix.player

import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import org.json.JSONObject

/** Read-only public Audius catalog. No account, access-gate bypass, or user audio upload. */
internal object AudiusCatalog {
    data class Song(val id:String,val title:String,val artist:String,val genre:String,val seconds:Long,val downloadable:Boolean,val streamable:Boolean,val date:String="",val permalink:String="")
    private val idPattern=Regex("[A-Za-z0-9]{1,64}")
    private fun publicGate(o:JSONObject,k:String):Boolean{
        if(!o.has(k)||o.isNull(k))return true
        return o.optJSONObject(k)?.length()==0
    }
    fun parse(json:String):List<Song>{
        val value=JSONObject(json).get("data");val data=when(value){is org.json.JSONArray->value;is JSONObject->org.json.JSONArray().put(value);else->throw IllegalArgumentException("Некорректный ответ Audius")}
        return (0 until minOf(50,data.length())).mapNotNull{i->
            val o=data.optJSONObject(i)?:return@mapNotNull null
            val id=o.optString("id")
            val title=o.optString("title").trim().take(200)
            if(!idPattern.matches(id)||title.isBlank()||o.optBoolean("is_delete")||o.optBoolean("is_unlisted"))return@mapNotNull null
            val access=o.optJSONObject("access")
            val download=o.optBoolean("is_downloadable",false)&&publicGate(o,"download_conditions")&&
                (access==null||!access.has("download")||access.optBoolean("download",false))
            val stream=o.optBoolean("is_streamable",false)&&publicGate(o,"stream_conditions")&&
                (access==null||!access.has("stream")||access.optBoolean("stream",false))
            Song(id,title,o.optJSONObject("user")?.optString("name")?.take(200).orEmpty(),o.optString("genre").take(80),
                o.optLong("duration",0).coerceIn(0,86400),download,stream,o.optString("release_date").take(10),o.optString("permalink").take(500))
        }.distinctBy{it.id}
    }
    private fun get(path:String):List<Song>{
        val c=URL("https://api.audius.co/v1/"+path).openConnection() as HttpURLConnection
        try{
            c.instanceFollowRedirects=false;c.connectTimeout=8000;c.readTimeout=8000
            c.setRequestProperty("Accept","application/json")
            c.setRequestProperty("User-Agent","RemixPlayer/0.66 (catalog)")
            require(c.responseCode==200){"Audius: HTTP "+c.responseCode}
            val text=c.inputStream.use{input->
                val out=java.io.ByteArrayOutputStream();val buf=ByteArray(8192)
                while(true){check(!Thread.currentThread().isInterrupted);val n=input.read(buf);if(n<0)break
                    require(out.size()+n<=2*1024*1024){"Ответ каталога слишком большой"};out.write(buf,0,n)}
                out.toString("UTF-8")
            }
            return parse(text)
        }finally{c.disconnect()}
    }
    fun search(query:String):List<Song>{
        require(query.isNotBlank()&&query.length<=200)
        return get("tracks/search?query="+URLEncoder.encode(query.trim(),"UTF-8")+"&limit=30")
    }
    fun trending()=get("tracks/trending?time=week&limit=50")
    fun getTrack(id:String):Song?{require(idPattern.matches(id));return get("tracks/"+id).singleOrNull{it.id==id}}
    fun streamUrl(song:Song):String?=CatalogMediaPolicy.audiusStream(song.id,song.streamable)
    fun latest()=get("tracks/latest?limit=50")
    fun underground()=get("tracks/trending/underground?limit=50")
    fun pageUrl(song:Song):String?=song.permalink.takeIf{it.matches(Regex("/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"))}?.let{"https://audius.co"+it}
    fun downloadUrl(song:Song):String{
        require(song.downloadable&&idPattern.matches(song.id)){"Автор не разрешил скачивание"}
        return "https://api.audius.co/v1/tracks/"+song.id+"/download"
    }
}
