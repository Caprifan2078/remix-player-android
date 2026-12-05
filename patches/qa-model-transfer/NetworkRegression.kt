package app.remix.player
import java.io.*
import java.net.*
import java.security.MessageDigest
import javax.net.ssl.SSLException

// Standalone JVM test fixtures, not part of Android production sources.
object WhisperModelSpec { data class Model(val source:String,val size:Long,val sha:String); val models=emptyList<Model>(); const val maxBytes=3_000_000_000L }
object WorkProgress { enum class DownloadStage { CONNECT,TRANSFER,RETRY,VERIFY,VERIFIED } }
object VerifiedDownload { fun matches(file:File,sha:String)=digest(file.readBytes())==sha }
fun digest(b:ByteArray)=MessageDigest.getInstance("SHA-256").digest(b).joinToString(""){"%02x".format(it)}

fun main(){
 val data=ByteArray(180000){(it*37).toByte()}; val origin=URI("https://huggingface.co/test")
 val dir=kotlin.io.path.createTempDirectory("model-regression").toFile()
 try {
  for(kind in listOf("reset","eof","timeout","tls","disklike","repeat","sha","cancel")){
   var calls=0;val offsets=mutableListOf<Int>();val retries=mutableListOf<Long>();val f=File(dir,kind)
   fun failure():IOException=when(kind){"reset","repeat","cancel"->SocketException("reset");"eof"->EOFException("early end");"timeout"->SocketTimeoutException("timed out");"tls"->SSLException("TLS failure");else->IOException("other")}
   var error:Throwable?=null
   try{WhisperDownload.transfer(origin,f,data.size.toLong(),if(kind=="sha")"0".repeat(64) else digest(data),{n,stage->if(stage==WorkProgress.DownloadStage.RETRY)retries.add(n)},open={uri->
    val attempt=++calls
    object:HttpURLConnection(uri.toURL()){
     override fun connect(){};override fun disconnect(){};override fun usingProxy()=false
     private fun offset()=getRequestProperty("Range")?.removePrefix("bytes=")?.removeSuffix("-")?.toInt()?:0
     override fun getResponseCode()=if(offset()==0)200 else 206
     override fun getContentLengthLong()=(data.size-offset()).toLong()
     override fun getHeaderField(name:String?)=if(name=="Content-Range"&&offset()>0)"bytes ${offset()}-${data.lastIndex}/${data.size}" else null
     override fun getInputStream():InputStream {
      var pos=offset();offsets.add(pos)
      return object:InputStream(){
       override fun read():Int=error("unexpected single read")
       override fun read(b:ByteArray,off:Int,len:Int):Int {
        if(kind!="sha"&&(attempt==1||kind=="repeat")&&pos>=offset()+65536){if(kind=="cancel")Thread.currentThread().interrupt();throw failure()}
        if(pos==data.size){if(kind=="repeat")throw failure();return -1}
        val n=minOf(len,data.size-pos,65536);data.copyInto(b,off,pos,pos+n);pos+=n;return n
       }
      }
     }
    }
   },pause={})}catch(e:Throwable){error=e}
   when(kind){
    "reset","eof","timeout"->{check(error==null){"$kind failed: $error"};check(calls==2&&offsets==listOf(0,65536)&&retries==listOf(65536L));check(f.readBytes().contentEquals(data))}
    "repeat"->{check(error!=null&&calls==3&&!f.exists());check(offsets==listOf(0,65536,131072))}
    "cancel"->{check(error is InterruptedException&&Thread.currentThread().isInterrupted&&calls==1&&!f.exists());Thread.interrupted()}
    else->{check(error!=null&&calls==1&&!f.exists())}
   }
   println("PASS $kind calls=$calls offsets=$offsets")
  }
  headerRegression(dir,data,origin)
 }finally{dir.deleteRecursively()}
}

private fun headerRegression(dir:File,data:ByteArray,origin:URI){
 for(kind in listOf("header-reset","header-eof","header-repeat","header-tls","header-cancel","resume-header-reset")){
  var calls=0;val offsets=mutableListOf<Int>();val retries=mutableListOf<Long>();val f=File(dir,kind)
  val error=runCatching{WhisperDownload.transfer(origin,f,data.size.toLong(),digest(data),{n,stage->if(stage==WorkProgress.DownloadStage.RETRY)retries.add(n)},open={uri->
   val attempt=++calls
   object:HttpURLConnection(uri.toURL()){
    override fun connect(){};override fun disconnect(){};override fun usingProxy()=false
    private fun offset()=getRequestProperty("Range")?.removePrefix("bytes=")?.removeSuffix("-")?.toInt()?:0
    override fun getResponseCode():Int {
     offsets.add(offset())
     if(kind=="resume-header-reset"&&attempt==2)throw SocketException("header reset on resume")
     if(kind=="header-repeat"||attempt==1)when(kind){
      "header-reset","header-repeat"->throw SocketException("header reset")
      "header-eof"->throw EOFException("header EOF")
      "header-tls"->throw SSLException("TLS failure")
      "header-cancel"->{Thread.currentThread().interrupt();throw SocketException("cancelled")}
     }
     return if(offset()==0)200 else 206
    }
    override fun getContentLengthLong()=(data.size-offset()).toLong()
    override fun getHeaderField(name:String?)=if(name=="Content-Range"&&offset()>0)"bytes ${offset()}-${data.lastIndex}/${data.size}" else null
    override fun getInputStream():InputStream {
     if(kind!="resume-header-reset"||attempt!=1)return ByteArrayInputStream(data,offset(),data.size-offset())
     return object:InputStream(){
      var first=true
      override fun read():Int=error("unexpected single read")
      override fun read(b:ByteArray,off:Int,len:Int):Int {
       if(!first)throw SocketException("body reset")
       first=false;check(len>=65536);data.copyInto(b,off,0,65536);return 65536
      }
     }
    }
   }
  },pause={})}.exceptionOrNull()
  when(kind){
   "header-reset","header-eof"->{check(error==null){"$kind failed: $error"};check(calls==2&&offsets==listOf(0,0)&&retries==listOf(0L));check(f.readBytes().contentEquals(data))}
   "resume-header-reset"->{check(error==null){"$kind failed: $error"};check(calls==3&&offsets==listOf(0,65536,65536)&&retries==listOf(65536L,65536L));check(f.readBytes().contentEquals(data))}
   "header-repeat"->check(error!=null&&calls==3&&!f.exists())
   "header-tls"->check(error is SSLException&&calls==1&&!f.exists())
   "header-cancel"->{check(error is InterruptedException&&Thread.currentThread().isInterrupted&&calls==1&&!f.exists());Thread.interrupted()}
  }
  println("PASS $kind calls=$calls offsets=$offsets")
 }
}
