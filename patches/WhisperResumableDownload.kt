package app.remix.player

import java.io.File
import java.io.FileOutputStream
import java.net.URI
import java.net.HttpURLConnection

/** Resume only private temporary bytes owned by this invocation. Every completed
 * artifact is checked against the exact pinned size and on-disk SHA-256. */
object WhisperDownload {
    private val hosts=setOf("huggingface.co","cdn-lfs.huggingface.co","cdn-lfs.hf.co","cdn-lfs-us-1.hf.co","cas-bridge.xethub.hf.co","us.aws.cdn.hf.co","us.gcp.cdn.hf.co","cdn-lfs-eu-1.hf.co","transfer.xethub.hf.co","transfer.xethub-eu.hf.co")
    fun allowed(uri:URI)=uri.scheme=="https"&&uri.host?.lowercase(java.util.Locale.ROOT) in hosts&&uri.userInfo==null&&uri.fragment==null&&uri.port in listOf(-1,443)
    fun source(spec:WhisperModelSpec.Model):URI {require(spec in WhisperModelSpec.models);return URI(spec.source.replace("/blob/","/resolve/"))}
    fun redirect(from:URI,to:String)=from.resolve(to).also{require(allowed(it)){"Неподдерживаемый сервер загрузки модели"}}
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException("Отменено")}
    private val rangePattern=Regex("""bytes ([0-9]{1,19})-([0-9]{1,19})/([0-9]{1,19})""",RegexOption.IGNORE_CASE)
    /** A 200 response to Range means restart; never append a full response.
     * Accept partial content only when its range exactly describes the suffix. */
    internal fun responseStart(code:Int,offset:Long,size:Long,range:String?,length:Long,encoding:String?):Long {
        require(size>0&&offset in 0 until size){"Неверный размер модели"}
        require(encoding.isNullOrBlank()||encoding.equals("identity",true)){"Неожиданное кодирование модели"}
        val start=when(code){
            200->{require(range==null){"Неожиданный Content-Range"};0L}
            206->{
                require(offset>0){"Незапрошенный частичный ответ"}
                val match=rangePattern.matchEntire(range.orEmpty())?:error("Некорректный Content-Range")
                val a=match.groupValues[1].toLongOrNull()
                val b=match.groupValues[2].toLongOrNull()
                val total=match.groupValues[3].toLongOrNull()
                require(a==offset&&b==size-1&&total==size){"Сервер вернул другой диапазон"}
                offset
            }
            else->throw ModelTransferRetry.HttpFailure(code)
        }
        require(length==-1L||length==size-start){"Неожиданный размер ответа"}
        return start
    }
    fun fetch(spec:WhisperModelSpec.Model,file:File,progress:(Int)->Unit){
        var high=-1
        fetchDetailed(spec,file){bytes,stage->
            val value=if(stage==WorkProgress.DownloadStage.VERIFIED)100 else (bytes*99/spec.size).toInt()
            if(value>high){high=value;progress(value)}
        }
    }
    internal fun fetchDetailed(spec:WhisperModelSpec.Model,file:File,progress:(Long,WorkProgress.DownloadStage)->Unit){
        require(spec in WhisperModelSpec.models)
        transfer(source(spec),file,spec.size,spec.sha,progress)
    }
    /** Injectable transport for deterministic interrupted-stream tests; production
     * always uses the same restricted HTTPS allowlist and real connections. */
    internal fun transfer(origin:URI,file:File,size:Long,sha:String,progress:(Long,WorkProgress.DownloadStage)->Unit,
                          open:(URI)->HttpURLConnection={it.toURL().openConnection() as HttpURLConnection},
                          pause:(Long)->Unit={Thread.sleep(it)}){
        require(allowed(origin)&&!file.exists()&&size in 1..WhisperModelSpec.maxBytes&&sha.matches(Regex("[a-f0-9]{64}")))
        try{
            ModelTransferRetry.run(onRetry={
                cancelled();require(file.length() in 0..size)
                progress(file.length(),WorkProgress.DownloadStage.RETRY)
            },pause=pause){
                cancelled()
                val offset=file.length()
                require(offset in 0..size)
                progress(offset,WorkProgress.DownloadStage.CONNECT)
                if(offset<size)fetchSuffix(origin,file,size,offset,progress,open)
                require(file.isFile&&file.length()==size){"Неполная модель"}
                cancelled()
                progress(size,WorkProgress.DownloadStage.VERIFY)
                require(VerifiedDownload.matches(file,sha)){"SHA-256 не совпадает"}
                cancelled()
                progress(size,WorkProgress.DownloadStage.VERIFIED)
            }
        }catch(e:Throwable){file.delete();throw e}
    }
    private fun fetchSuffix(origin:URI,file:File,size:Long,offset:Long,progress:(Long,WorkProgress.DownloadStage)->Unit,
                            open:(URI)->HttpURLConnection){
        var uri=origin
        for(hop in 0..5){
            cancelled();require(allowed(uri))
            val c=open(uri)
            try{
                c.instanceFollowRedirects=false;c.connectTimeout=15000;c.readTimeout=20000
                c.setRequestProperty("Accept-Encoding","identity")
                if(offset>0)c.setRequestProperty("Range","bytes=$offset-")
                val code=ModelTransferRetry.readNetwork{c.responseCode}
                if(code in listOf(301,302,303,307,308)){
                    require(hop<5){"Слишком много перенаправлений"}
                    uri=redirect(uri,c.getHeaderField("Location")?:error("Нет адреса перенаправления"));continue
                }
                if(code!=200&&code!=206)throw ModelTransferRetry.HttpFailure(code,c.getHeaderField("Retry-After"))
                val start=responseStart(code,offset,size,c.getHeaderField("Content-Range"),c.contentLengthLong,c.getHeaderField("Content-Encoding"))
                require(file.length()==offset){"Временный файл изменился"}
                var total=start;var last=-1
                val directory=file.absoluteFile.parentFile?:error("Нет папки модели")
                ModelTransferRetry.readNetwork{c.inputStream}.buffered().use{input->
                    FileOutputStream(file,start>0).buffered().use{out->
                        progress(start,WorkProgress.DownloadStage.TRANSFER)
                        val bytes=ByteArray(65536)
                        while(true){
                            cancelled()
                            val n=ModelTransferRetry.readNetwork{input.read(bytes)}
                            if(n<0)break
                            if(n==0)throw ModelTransferRetry.Truncated()
                            require(n.toLong()<=size-total&&directory.usableSpace>16L*1024*1024){"Недостаточно места или неверный размер"}
                            out.write(bytes,0,n);total+=n
                            val p=(total*99/size).toInt()
                            if(p!=last){last=p;progress(total,WorkProgress.DownloadStage.TRANSFER)}
                        }
                    }
                }
                if(total!=size)throw ModelTransferRetry.Truncated()
                require(file.length()==size){"Неверный размер сохранённой модели"}
                return
            }finally{c.disconnect()}
        }
        error("Слишком много перенаправлений")
    }
}
