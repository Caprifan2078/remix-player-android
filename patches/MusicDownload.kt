package app.remix.player

import android.content.Context
import android.media.MediaMetadataRetriever
import java.io.File
import java.net.URI
import java.net.HttpURLConnection
import java.util.UUID

/** Explicit downloads. Redirects are allowed only for a trusted provider, never stream URLs. */
object MusicDownload {
    fun fetch(context:Context,url:String,progress:(Int)->Unit):File=fetch(context,url,null,progress)
    fun fetch(context:Context,url:String,provider:String?,progress:(Int)->Unit):File{
        var current=url.trim()
        require(CatalogMediaPolicy.validHttps(current)!=null){"Нужна прямая HTTPS-ссылка на аудио"}
        require(provider==null||provider=="Jamendo"||provider=="Audius")
        if(provider=="Jamendo")require(CatalogMediaPolicy.jamendo(current)!=null)
        if(provider=="Audius")require(Regex("https://api\\.audius\\.co/v1/tracks/[A-Za-z0-9]{1,64}/download").matches(current))
        val dir=File(context.filesDir,"downloads").apply{mkdirs()}
        val file=File(dir,UUID.randomUUID().toString()+".part")
        var conn:HttpURLConnection?=null
        try{
            var redirects=0
            val visited=HashSet<String>()
            while(true){
                check(!Thread.currentThread().isInterrupted)
                require(visited.add(current)){"Циклический редирект"}
                val c=URI(current).toURL().openConnection() as HttpURLConnection
                conn=c
                c.instanceFollowRedirects=false;c.connectTimeout=15000;c.readTimeout=15000
                c.setRequestProperty("Accept","audio/*, application/octet-stream")
                val code=c.responseCode
                if(code==200)break
                if(code in listOf(301,302,303,307,308)&&provider!=null&&redirects++<4){
                    val next=CatalogMediaPolicy.redirect(provider,current,c.getHeaderField("Location").orEmpty())?:error("Неподдерживаемый адрес файла")
                    c.disconnect();conn=null;current=next;continue
                }
                error("Источник не выдал файл (HTTP $code)")
            }
            val c=checkNotNull(conn)
            val type=c.contentType?.substringBefore(';')?.lowercase(java.util.Locale.ROOT)?:""
            require(type.startsWith("audio/")||type in setOf("application/octet-stream","application/ogg")){"Ссылка не ведёт на аудиофайл"}
            val max=200L*1024*1024;val length=c.contentLengthLong
            require(length<=max)
            var total=0L;var last=-1
            c.inputStream.buffered().use{input->file.outputStream().buffered().use{out->
                val b=ByteArray(65536)
                while(true){
                    check(!Thread.currentThread().isInterrupted)
                    val n=input.read(b);if(n<0)break
                    total+=n;require(total<=max&&dir.usableSpace>8L*1024*1024){"Размер или свободное место"}
                    out.write(b,0,n)
                    if(length>0){val p=(100*total/length).toInt().coerceIn(0,100);if(p!=last){last=p;progress(p)}}
                }
            }}
            require(total>0&&(length<0||total==length)){"Неполная загрузка"}
            check(!Thread.currentThread().isInterrupted)
            val r=MediaMetadataRetriever()
            try{r.setDataSource(file.absolutePath);require((r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()?:0)>0&&r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_HAS_AUDIO)=="yes"){"Аудиофайл не распознан"}}finally{r.release()}
            val ext=when(type){"audio/mpeg"->"mp3";"audio/flac","audio/x-flac"->"flac";"audio/wav","audio/x-wav"->"wav";"audio/ogg","application/ogg","audio/opus"->"ogg";"audio/mp4","audio/aac"->"m4a";else->"audio"}
            val done=File(dir,file.nameWithoutExtension+".$ext")
            check(file.renameTo(done));return done
        }finally{conn?.disconnect();file.delete()}
    }
}
