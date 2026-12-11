package app.remix.player

import android.util.AtomicFile
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Private, bounded checkpoint. Saving a proposal never applies it to the library. */
internal object CatalogueScanCheckpoint {
    private const val MAX_CHARS=12_000_000
    private const val MAX_BYTES=32_000_000L
    data class Data(val tracks:List<LibraryLyricsPlan.Track>,val rows:List<LibraryLyricsPlan.Result>)
    fun save(file:File, tracks:List<LibraryLyricsPlan.Track>,rows:List<LibraryLyricsPlan.Result>):Boolean {
        if(tracks.isEmpty()||tracks.size>1000||rows.size>tracks.size)return false
        var chars=0L
        for(t in tracks) chars+=t.id.length.toLong()+t.title.length+t.artist.length+t.group.length+t.own.length+t.effective.length
        for((i,r) in rows.withIndex()) {
            if(r.track!=tracks[i])return false
            chars+=r.raw?.length?:0
        }
        if(chars>MAX_CHARS)return false
        return try {
            val ts=JSONArray()
            for(t in tracks)ts.put(JSONObject().put("id",t.id).put("title",t.title).put("artist",t.artist)
                .put("group",t.group).put("ratio",t.ratio?:JSONObject.NULL).put("own",t.own).put("effective",t.effective))
            val rs=JSONArray()
            for(r in rows)rs.put(JSONObject().put("status",r.status.name).put("raw",r.raw?:JSONObject.NULL))
            val bytes=JSONObject().put("version",1).put("tracks",ts).put("rows",rs).toString().toByteArray(Charsets.UTF_8)
            if(bytes.size>MAX_BYTES)return false
            val atomic=AtomicFile(file);val stream=atomic.startWrite()
            try{stream.write(bytes);atomic.finishWrite(stream)}catch(e:Exception){atomic.failWrite(stream);throw e}
            true
        }catch(e:Exception){false}
    }
    fun load(file:File):Data? { return try {
        val atomic=AtomicFile(file)
        // AtomicFile.openRead also recovers the previous version after an interrupted write.
        val bytes=atomic.openRead().use { input ->
            val out=java.io.ByteArrayOutputStream();val buffer=ByteArray(8192);var total=0L
            while(true){val n=input.read(buffer);if(n<0)break;total+=n;if(total>MAX_BYTES)return null;out.write(buffer,0,n)}
            out.toByteArray()
        }
        val root=JSONObject(String(bytes,Charsets.UTF_8));if(root.getInt("version")!=1)return null
        val ts=root.getJSONArray("tracks");val rs=root.getJSONArray("rows")
        if(ts.length() !in 1..1000||rs.length()>ts.length())return null
        val tracks=ArrayList<LibraryLyricsPlan.Track>(ts.length())
        for(i in 0 until ts.length()){
            val t=ts.getJSONObject(i);val ratio=if(t.isNull("ratio"))null else t.getDouble("ratio")
            if(ratio!=null&&!ratio.isFinite())return null
            tracks.add(LibraryLyricsPlan.Track(t.getString("id"),t.getString("title"),t.getString("artist"),t.getString("group"),ratio,t.getString("own"),t.getString("effective")))
        }
        val rows=ArrayList<LibraryLyricsPlan.Result>(rs.length())
        for(i in 0 until rs.length()){
            val r=rs.getJSONObject(i);val status=LibraryLyricsPlan.Status.valueOf(r.getString("status"))
            val raw=if(r.isNull("raw"))null else r.getString("raw")
            if(raw!=null&&(raw.length>150_000||status !in setOf(LibraryLyricsPlan.Status.TIMED,LibraryLyricsPlan.Status.WORDS)))return null
            if(raw==null&&status in setOf(LibraryLyricsPlan.Status.TIMED,LibraryLyricsPlan.Status.WORDS))return null
            rows.add(LibraryLyricsPlan.Result(tracks[i],status,raw))
        }
        Data(tracks,rows)
    }catch(e:Exception){null} }
}
