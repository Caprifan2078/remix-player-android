package app.remix.player
import java.io.ByteArrayInputStream
import java.io.File
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URI
import java.net.SocketTimeoutException
import java.security.MessageDigest

private val origin=URI("https://huggingface.co/example/model")
private class Response(uri:URI,private val code:Int,private val payload:ByteArray,
                       private val headers:Map<String,String>,private val declared:Long,
                       private val expectedRange:String?,private val timeoutAtEnd:Boolean=false):HttpURLConnection(uri.toURL()){
    override fun connect(){}
    override fun disconnect(){}
    override fun usingProxy()=false
    override fun getResponseCode():Int{
        check(getRequestProperty("Accept-Encoding")=="identity")
        check(getRequestProperty("Range")==expectedRange)
        return code
    }
    override fun getContentLengthLong()=declared
    override fun getHeaderField(name:String?)=name?.let{headers[it]}
    override fun getInputStream():InputStream{
        val body=ByteArrayInputStream(payload)
        if(!timeoutAtEnd)return body
        return object:InputStream(){
            override fun read():Int=body.read().also{if(it<0)throw SocketTimeoutException("fixture timeout")}
            override fun read(b:ByteArray,off:Int,len:Int):Int=body.read(b,off,len).also{if(it<0)throw SocketTimeoutException("fixture timeout")}
        }
    }
}
fun main(){
    val bytes=ByteArray(200_000){(it*31%251).toByte()}
    val size=bytes.size.toLong()
    val cut=73_001
    val sha=MessageDigest.getInstance("SHA-256").digest(bytes).joinToString(""){"%02x".format(it)}
    val prefix=bytes.copyOfRange(0,cut)
    val suffix=bytes.copyOfRange(cut,bytes.size)
    val dir=kotlin.io.path.createTempDirectory("resume-qa").toFile()
    val file=File(dir,"weights.part")
    val validRange="bytes $cut-"+(size-1)+"/$size"
    val stages=mutableListOf<Pair<Long,WorkProgress.DownloadStage>>()
    fun run(responses:List<(URI)->Response>,checksum:String=sha):Int{
        check(!file.exists());stages.clear();var calls=0
        WhisperDownload.transfer(origin,file,size,checksum,{n,s->stages.add(n to s)},
            open={uri->responses[calls++](uri)},pause={})
        return calls
    }
    fun first(timeout:Boolean=false):(URI)->Response={uri->Response(uri,200,prefix,emptyMap(),size,null,timeout)}
    fun rest(range:String=validRange,body:ByteArray=suffix):(URI)->Response={uri->Response(uri,206,body,mapOf("Content-Range" to range),suffix.size.toLong(),"bytes=$cut-")}
    fun verified(){
        check(file.readBytes().contentEquals(bytes))
        check(stages.last()==(size to WorkProgress.DownloadStage.VERIFIED))
        check(stages.any{it.first==cut.toLong()&&it.second==WorkProgress.DownloadStage.RETRY})
        check(file.delete())
    }
    try{
        check(run(listOf(first(),rest()))==2);verified()
        check(run(listOf(first(true),rest()))==2);verified()
        check(run(listOf(first(),{uri->Response(uri,200,bytes,emptyMap(),size,"bytes=$cut-")}))==2);verified()
        check(run(listOf(first(),{uri->Response(uri,302,byteArrayOf(),mapOf("Location" to "https://cdn-lfs.hf.co/model"),0,"bytes=$cut-")},rest()))==3);verified()
        check(runCatching{run(listOf(first(),rest("bytes 1-"+(size-1)+"/$size")))}.isFailure)
        check(!file.exists()&&stages.none{it.second==WorkProgress.DownloadStage.VERIFIED})
        check(runCatching{run(listOf(first(),rest()),"0".repeat(64))}.isFailure)
        check(!file.exists()&&stages.none{it.second==WorkProgress.DownloadStage.VERIFIED})
        var tries=0
        check(runCatching{
            WhisperDownload.transfer(origin,file,size,sha,{_,_->},open={uri->
                tries++;Response(uri,if(tries==1)200 else 503,if(tries==1)prefix else byteArrayOf(),emptyMap(),if(tries==1)size else 0,if(tries==1)null else "bytes=$cut-")
            },pause={})
        }.isFailure&&tries==3&&!file.exists())
        try{
            check(runCatching{
                WhisperDownload.transfer(origin,file,size,sha,{_,stage->if(stage==WorkProgress.DownloadStage.RETRY)Thread.currentThread().interrupt()},
                    open={uri->first()(uri)},pause={error("Cancelled before backoff")})
            }.exceptionOrNull() is InterruptedException)
            check(!file.exists())
        }finally{Thread.interrupted()}
        val response=WhisperDownload::responseStart
        repeat(2000){i->
            val n=i.toLong()+1;val total=n+100
            check(response(206,n,total,"bytes $n-"+(total-1)+"/$total",100,null)==n)
            check(response(200,n,total,null,total,"identity")==0L)
            check(runCatching{response(206,n,total,"bytes "+(n-1)+"-"+(total-1)+"/$total",101,null)}.isFailure)
            check(runCatching{response(206,n,total,"bytes $n-"+(total-2)+"/$total",99,null)}.isFailure)
            check(runCatching{response(206,n,total,"bytes $n-"+(total-1)+"/$total",100,"gzip")}.isFailure)
            check(runCatching{response(200,n,total,null,total-n,null)}.isFailure)
        }
        check(runCatching{response(206,0,10,"bytes 0-9/10",10,null)}.isFailure)
        check(runCatching{response(206,1,10,"bytes 1-9/9999999999999999999",9,null)}.isFailure)
        println("PASS: interrupted stream resume, timeout, full-response fallback, redirect, digest, cancellation, exhaustion, 12000 range checks")
    }finally{dir.deleteRecursively()}
}
