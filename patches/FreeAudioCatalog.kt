package app.remix.player

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URLEncoder
import java.net.URL
import java.util.Locale

/** Keyless search of freely licensed audio files. Only verified Commons file URLs
 * and explicit recognized licenses are offered for download. */
internal object FreeAudioCatalog {
    data class Song(val id:String,val title:String,val artist:String,val date:String,val audio:String,val license:String,val page:String)
    private val allowedMimes=setOf("audio/mpeg","audio/ogg","application/ogg","audio/flac","audio/x-flac","audio/wav","audio/x-wav","audio/opus","audio/mp4")
    private val tags=Regex("<[^>]*>")
    private fun clean(s:String)=tags.replace(s," ").replace("&amp;","&").replace("&quot;","\"").replace("&#39;","'").replace("&lt;","<").replace("&gt;",">").replace(Regex("\\s+")," ").trim().take(300)
    private fun validLicense(s:String):Boolean{
        val l=s.trim().lowercase(Locale.ROOT)
        return l=="public domain"||l=="cc0"||l=="cc0 1.0"||l.matches(Regex("cc by(?:-sa)? (?:1\\.0|2\\.0|2\\.5|3\\.0|4\\.0)"))
    }
    fun parse(raw:String):List<Song>{
        require(raw.length<=2_097_152)
        val root=JSONObject(raw)
        if(root.has("error"))throw java.io.IOException("Ошибка каталога Commons")
        val rows=root.optJSONObject("query")?.optJSONArray("pages")?:return emptyList()
        return (0 until minOf(rows.length(),25)).mapNotNull{i->
            val row=rows.optJSONObject(i)?:return@mapNotNull null
            val id=row.optLong("pageid").takeIf{it>0}?.toString()?:return@mapNotNull null
            val info=row.optJSONArray("imageinfo")?.optJSONObject(0)?:return@mapNotNull null
            if(info.optString("mime") !in allowedMimes)return@mapNotNull null
            val url=info.optString("url")
            val u=CatalogMediaPolicy.validHttps(url)?:return@mapNotNull null
            if(u.host!="upload.wikimedia.org"||!u.path.startsWith("/wikipedia/commons/"))return@mapNotNull null
            val size=info.optLong("size",-1)
            if(size !in 1..209715200L)return@mapNotNull null
            val meta=info.optJSONObject("extmetadata")?:return@mapNotNull null
            fun m(key:String)=clean(meta.optJSONObject(key)?.optString("value").orEmpty())
            val license=m("LicenseShortName")
            if(!validLicense(license))return@mapNotNull null
            val title=row.optString("title").removePrefix("File:").substringBeforeLast('.').replace('_',' ').trim().take(300)
            if(title.isBlank())return@mapNotNull null
            val artist=m("Artist").ifBlank{"Автор указан на странице файла"}
            if(license.lowercase(Locale.ROOT).startsWith("cc by")&&m("Artist").isBlank())return@mapNotNull null
            val date=m("DateTimeOriginal").takeIf{it.matches(Regex("\\d{4}(?:-\\d{2}-\\d{2})?"))}.orEmpty()
            Song(id,title,artist,date,url,license,"https://commons.wikimedia.org/?curid="+id)
        }.distinctBy{it.id}
    }
    private var lastRequest=0L
    @Synchronized fun search(term:String):List<Song>{
        require(term.isNotBlank()&&term.length<=200)
        val elapsed=System.nanoTime()/1_000_000L-lastRequest
        if(elapsed in 0..999)Thread.sleep(1000-elapsed)
        lastRequest=System.nanoTime()/1_000_000L
        val query=URLEncoder.encode(term+" filetype:audio","UTF-8")
        val url="https://commons.wikimedia.org/w/api.php?action=query&format=json&formatversion=2&generator=search&gsrnamespace=6&gsrlimit=25&gsrsearch="+query+"&prop=imageinfo&iiprop=url%7Csize%7Cmime%7Cextmetadata&iiextmetadatafilter=LicenseShortName%7CArtist%7CDateTimeOriginal"
        val c=URL(url).openConnection() as HttpURLConnection
        try{
            c.connectTimeout=6000;c.readTimeout=6000;c.instanceFollowRedirects=false
            c.setRequestProperty("User-Agent","RemixPlayer/0.66 (https://github.com/Caprifan2078/remix-player-android)")
            c.setRequestProperty("Accept","application/json")
            require(c.responseCode==200){"Commons: HTTP "+c.responseCode}
            val text=c.inputStream.use{input->val out=java.io.ByteArrayOutputStream();val b=ByteArray(8192);val end=System.nanoTime()+12_000_000_000L;while(true){
                if(Thread.currentThread().isInterrupted)throw InterruptedException()
                if(System.nanoTime()>end)throw java.io.IOException("Время запроса истекло")
                val n=input.read(b);if(n<0)break;if(out.size()+n>2_097_152)throw java.io.IOException("Ответ слишком большой");out.write(b,0,n)
            };out.toString("UTF-8")}
            return parse(text)
        }finally{c.disconnect()}
    }
}
