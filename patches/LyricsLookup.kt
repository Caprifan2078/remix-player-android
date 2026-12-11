package app.remix.player
import java.io.IOException
import java.net.HttpURLConnection
import org.json.JSONException
import java.net.URL
import java.net.URLEncoder
import org.json.JSONObject
import org.json.JSONArray

/** Explicit opt-in lookup. Only title, artist and optional duration leave the device. */
object LyricsLookup {
    data class Result(val title:String,val artist:String,val seconds:Long,val synced:String?,val plain:String?)
    private fun enc(s:String)=URLEncoder.encode(s.take(200),"UTF-8")
    private fun request(path:String,budget:LyricRequestPlan.Budget,exact:Boolean=false):String?{
        budget.remaining();LyricRequestPlan.checkCooldown()
        val c=URL("https://lrclib.net/api/"+path).openConnection() as HttpURLConnection
        try{
            c.connectTimeout=budget.remaining();c.readTimeout=budget.remaining();c.instanceFollowRedirects=false
            c.setRequestProperty("User-Agent","RemixPlayer/0.66 (https://github.com/Caprifan2078/remix-player-android)");c.setRequestProperty("Accept","application/json")
            val code=c.responseCode
            if(code==429) LyricRequestPlan.rememberRateLimit(c.getHeaderField("Retry-After"))
            budget.remaining();if(code==404||exact&&code==400)return null;if(code!=200)throw LyricRequestPlan.HttpFailure(code)
            return c.inputStream.use{input->val out=java.io.ByteArrayOutputStream();val b=ByteArray(8192);var total=0;while(true){c.readTimeout=budget.remaining();val n=input.read(b);if(n<0)break;total+=n;if(total>2*1024*1024)throw IOException("Ответ слишком большой");out.write(b,0,n)};out.toString("UTF-8")}
        }finally{c.disconnect()}
    }
    private fun row(j:JSONObject):Result?{
        if(j.optBoolean("instrumental"))return null
        val title=j.optString("trackName").take(300);val artist=j.optString("artistName").take(300)
        val seconds=j.optDouble("duration",0.0).takeIf{it.isFinite()&&it in 0.0..86400.0}?.toLong()?:0
        fun value(k:String)=if(j.isNull(k))null else j.optString(k).takeIf{it.isNotBlank()&&it.length<=200000}
        val synced=value("syncedLyrics")?.takeIf{Lrc.parse(it).isNotEmpty()}
        val plain=value("plainLyrics")
        if(title.isBlank()||synced==null&&plain==null)return null
        return Result(title,artist,seconds,synced,plain)
    }
    private fun candidates(rows:List<Result>)=rows.map{LyricsMatch.Candidate(it.title,it.artist,it.seconds,it.synced!=null)}
    internal fun searchPaths(q:LyricsMatch.Query,manual:Boolean=false):List<String> = LyricsMatch.discoveryPaths(q,manual)
    data class SearchResult(val rows:List<Result>,val incomplete:Boolean)
    private fun load(path:String,budget:LyricRequestPlan.Budget):List<Result>{
        val text=request(path,budget)?:return emptyList()
        return try{
            val arr=JSONArray(text)
            (0 until minOf(arr.length(),30)).mapNotNull{i->arr.optJSONObject(i)?.let(::row)}
        }catch(e:JSONException){throw IOException("Некорректный ответ каталога",e)}
    }
    private fun collect(q:LyricsMatch.Query,durationSeconds:Long?,manual:Boolean,budget:LyricRequestPlan.Budget,seed:List<Result> = emptyList(),priorFailure:IOException?=null):SearchResult{
        if(q.title.isBlank())return SearchResult(emptyList(),false)
        val batch=LyricRequestPlan.collect(searchPaths(q,manual),budget,seed,priorFailure,load=::load){rows->
            LyricsMatch.manualStop(q,durationSeconds,candidates(rows))
        }
        return SearchResult(batch.rows,batch.incomplete)
    }
    fun searchDetailed(title:String,artist:String,durationSeconds:Long?=null,cancelled:()->Boolean={false}):SearchResult{
        val q=LyricsMatch.query(title,artist)
        val budget=LyricRequestPlan.Budget(cancelled,maxMillis=24_000L)
        var seed=emptyList<Result>()
        // Ask the catalogue for this exact recording before expanding the search.
        // A missing exact record is normal and never disables discovery.
        if(q.title.isNotBlank()&&q.artist.isNotBlank()&&durationSeconds!=null&&durationSeconds in 5..86400){
            try{
                val text=request("get-cached?track_name="+enc(q.title)+"&artist_name="+enc(q.artist)+"&album_name=&duration="+durationSeconds,budget,true)
                if(text!=null){
                    val candidate=row(JSONObject(text))
                    if(candidate!=null){
                        seed=listOf(candidate)
                        if(LyricsMatch.manualStop(q,durationSeconds,candidates(seed)))return SearchResult(seed,false)
                    }
                }
            }catch(e:IOException){budget.remaining()}
             catch(e:JSONException){budget.remaining()}
        }
        return collect(q,durationSeconds,true,budget,seed)
    }
    fun search(title:String,artist:String,durationSeconds:Long?=null,manual:Boolean=durationSeconds==null):List<Result>{
        val found=collect(LyricsMatch.query(title,artist),durationSeconds,manual,LyricRequestPlan.Budget())
        return if(!manual&&found.incomplete)emptyList()else found.rows
    }
    data class AutomaticResult(val match:Result?,val suggestions:List<Result>,val incomplete:Boolean=false)
    fun automatic(title:String,artist:String,durationSeconds:Long?):AutomaticResult{
        val q=LyricsMatch.query(title,artist);if(q.title.isBlank())return AutomaticResult(null,emptyList())
        val budget=LyricRequestPlan.Budget()
        var seed=emptyList<Result>();var failure:IOException?=null
        if(q.artist.isNotBlank()&&durationSeconds!=null&&durationSeconds>0){
            try{
                val exact=request("get-cached?track_name="+enc(q.title)+"&artist_name="+enc(q.artist)+"&album_name=&duration="+durationSeconds,budget,true)
                if(exact!=null){
                    val r=row(JSONObject(exact))
                    if(r!=null){
                        if(LyricsMatch.manualStop(q,durationSeconds,candidates(listOf(r))))return AutomaticResult(r,listOf(r))
                        seed=listOf(r)
                    }
                }
            }catch(e:JSONException){failure=IOException("Некорректный ответ каталога",e)}
             catch(e:IOException){failure=e}
        }
        val found=collect(q,durationSeconds,false,budget,seed,failure)
        val index=if(found.incomplete||!LyricsMatch.manualStop(q,durationSeconds,candidates(found.rows)))null else LyricsMatch.choose(q,durationSeconds,candidates(found.rows))
        return AutomaticResult(index?.let{found.rows[it]},found.rows,found.incomplete)
    }
    fun fetch(title:String,artist:String,durationSeconds:Long?):String?=automatic(title,artist,durationSeconds).match?.synced
}
