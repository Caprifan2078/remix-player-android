package app.remix.player

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import org.json.JSONObject

/** MusicBrainz returns recording metadata, not audio or download permissions. */
internal object RecordingCatalog {
    data class Song(val id:String,val title:String,val artist:String,val ms:Long,val date:String="",val edition:String="",val album:String="",val isrcs:Set<String> = emptySet())
    private val idPattern=Regex("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
    private val special=Regex("""[+\-!(){}\[\]^"~*?:\\/|&]""")
    fun query(term:String):String=term.trim().take(200).split(Regex("\\s+")).filter{it.isNotBlank()&&it.any{ch->ch.isLetterOrDigit()}}.take(16)
        .joinToString(" AND "){word->
            val escaped=special.replace(word){m->"\\"+m.value}
            "(recording:\"$escaped\" OR artist:\"$escaped\")"
        }
    fun editionQuery(term:String):String=term.trim().take(200).split(Regex("\\s+")).filter{it.any{ch->ch.isLetterOrDigit()}}.take(16).joinToString(" AND "){word->
        val escaped=special.replace(word){m->"\\"+m.value}
        if(word.matches(Regex("(?:19|20)\\d{2}"))) "(firstreleasedate:$word* OR recording:\"$escaped\" OR comment:\"$escaped\" OR release:\"$escaped\")"
        else "(recording:\"$escaped\" OR artist:\"$escaped\" OR comment:\"$escaped\" OR release:\"$escaped\")"
    }
    fun parse(raw:String):List<Song>{
        require(raw.length<=1_048_576)
        val entries=JSONObject(raw).optJSONArray("recordings")?:return emptyList()
        return (0 until minOf(entries.length(),20)).mapNotNull{i->
            val row=entries.optJSONObject(i)?:return@mapNotNull null
            val id=row.optString("id");val title=row.optString("title").trim().take(300)
            if(!idPattern.matches(id)||title.isBlank())return@mapNotNull null
            val credits=row.optJSONArray("artist-credit")
            val artist=if(credits==null)"" else (0 until minOf(credits.length(),20)).mapNotNull{k->
                val c=credits.optJSONObject(k)?:return@mapNotNull null
                c.optString("name",c.optJSONObject("artist")?.optString("name").orEmpty()).take(200)+c.optString("joinphrase").take(20)
            }.joinToString("").take(400)
            if(artist.isBlank())return@mapNotNull null
            val releases=row.optJSONArray("releases")
            val codes=row.optJSONArray("isrcs")
            val isrcs=if(codes==null)emptySet() else (0 until minOf(codes.length(),20)).mapNotNull{k->codes.optString(k).uppercase(java.util.Locale.ROOT).takeIf{it.matches(Regex("[A-Z]{2}[A-Z0-9]{3}[0-9]{7}"))}}.toSet()
            Song(id,title,artist,row.optLong("length",0).coerceIn(0,86_400_000),
                row.optString("first-release-date").take(10),row.optString("disambiguation").take(300),
                releases?.optJSONObject(0)?.optString("title")?.take(300).orEmpty(),isrcs)
        }.distinctBy{it.id}
    }
    private var lastRequest=0L
    @Synchronized fun search(term:String):List<Song>{
        val q=editionQuery(term);if(q.isBlank())return emptyList()
        val elapsed=System.nanoTime()/1_000_000L-lastRequest
        if(elapsed in 0..999)Thread.sleep(1000-elapsed)
        lastRequest=System.nanoTime()/1_000_000L
        val c=URL("https://musicbrainz.org/ws/2/recording/?fmt=json&limit=20&query="+URLEncoder.encode(q,"UTF-8")).openConnection() as HttpURLConnection
        try{
            c.connectTimeout=6000;c.readTimeout=6000;c.instanceFollowRedirects=false
            c.setRequestProperty("User-Agent","RemixPlayer/0.66 (https://github.com/Caprifan2078/remix-player-android)")
            c.setRequestProperty("Accept","application/json")
            if(c.responseCode!=200)throw IOException("MusicBrainz: HTTP "+c.responseCode)
            val text=c.inputStream.use{input->val out=java.io.ByteArrayOutputStream();val buf=ByteArray(8192);while(true){if(Thread.currentThread().isInterrupted)throw InterruptedException();val n=input.read(buf);if(n<0)break;if(out.size()+n>1_048_576)throw IOException("Ответ слишком большой");out.write(buf,0,n)};out.toString("UTF-8")}
            return parse(text)
        }finally{c.disconnect()}
    }
}
