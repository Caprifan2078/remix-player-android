package app.remix.player

import android.content.Context
import android.net.Uri
import ai.onnxruntime.*
import java.io.*
import java.nio.FloatBuffer
import java.nio.LongBuffer
import java.util.Locale
import kotlin.math.*

/** Opt-in experiment only: refine existing line timings, not unsupervised full-song ASR. */
internal object CtcLocal {
    data class Model(val lang:String,val chars:String,val sha:String,val url:String,val maxBytes:Long,val minRam:Long)
    val ru=Model("ru","ёабвгдежзийклмнопрстуфхцчшщъыьэюя","027f226a26c4ad2bb8cd6e4f56038b9013afc3cf6ccf2cdf9aecb092c3726344","https://huggingface.co/onnx-community/wav2vec2-large-xlsr-53-russian-ONNX/resolve/df5ba1d9e0f9a34c44eec437b441f4ae43c842eb/onnx/model_quantized.onnx",330_000_000L,3L*1024*1024*1024)
    val en=Model("en","ETAONIHSRDLUMWCFGYPBVK'XJQZ","1d9a366c27b2966625cd5035ac3db8847c53bba617169912bb251b42975a3a22","https://huggingface.co/onnx-community/wav2vec2-base-960h-ONNX/resolve/729c1a6730fb549c20a1c73a3d3f96f11020225e/onnx/model_quantized.onnx",100_000_000L,1536L*1024*1024)
    fun file(c:Context,m:Model)=File(c.filesDir,"ctc-"+m.lang+".onnx")
    private fun memory(c:Context,m:Model){
        val am=c.getSystemService(Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        val info=android.app.ActivityManager.MemoryInfo();am.getMemoryInfo(info)
        require(!info.lowMemory&&info.availMem>=m.minRam){"Недостаточно свободной ОЗУ для CTC"}
    }
    fun install(c:Context,m:Model,uri:Uri,status:(String)->Unit){
        memory(c,m);require(c.filesDir.usableSpace>m.maxBytes+32L*1024*1024){"Недостаточно места"}
        val tmp=File.createTempFile("ctc-",".part",c.filesDir)
        try{
            c.contentResolver.openInputStream(uri)?.use{input->tmp.outputStream().buffered().use{out->
                val b=ByteArray(65536);var total=0L
                while(true){if(Thread.currentThread().isInterrupted)throw InterruptedException();val n=input.read(b);if(n<0)break;if(n==0)continue;total+=n;require(total<=m.maxBytes);out.write(b,0,n)}
            }}?:error("Файл недоступен")
            status("Проверка SHA-256…");require(VerifiedDownload.matches(tmp,m.sha)){"Неверная модель CTC"}
            java.nio.file.Files.move(tmp.toPath(),file(c,m).toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE,java.nio.file.StandardCopyOption.REPLACE_EXISTING)
        }finally{tmp.delete()}
    }
    /** Download only the Russian artifact whose exact hash and license were checked
     * in QA116. Atomic replacement leaves the old model intact on any failure. */
    fun downloadRussian(c:Context,status:(String)->Unit){
        val m=ru;memory(c,m)
        require(c.filesDir.usableSpace>m.maxBytes+32L*1024*1024){"Недостаточно места"}
        val tmp=File.createTempFile("ctc-",".part",c.filesDir)
        try{
            ModelDnsRetry.run{
                var uri=java.net.URI(m.url);var complete=false
                for(hop in 0..5){
                    check(!Thread.currentThread().isInterrupted)
                    require(CtcDownloadPolicy.allowed(uri))
                    val conn=uri.toURL().openConnection() as java.net.HttpURLConnection
                    try{
                        conn.instanceFollowRedirects=false;conn.connectTimeout=15000;conn.readTimeout=15000
                        conn.setRequestProperty("Accept-Encoding","identity")
                        val code=conn.responseCode
                        if(code in listOf(301,302,303,307,308)){
                            require(hop<5);uri=CtcDownloadPolicy.redirect(uri,conn.getHeaderField("Location")?:error("Нет адреса перенаправления"));continue
                        }
                        require(code==200){"HTTP $code"}
                        val len=conn.contentLengthLong
                        require(len<=m.maxBytes)
                        var total=0L;var last=-1
                        conn.inputStream.buffered().use{input->tmp.outputStream().buffered().use{out->
                            val buf=ByteArray(65536)
                            while(true){
                                if(Thread.currentThread().isInterrupted)throw InterruptedException()
                                val n=input.read(buf);if(n<0)break;if(n==0)continue
                                total+=n;require(total<=m.maxBytes&&c.filesDir.usableSpace>32L*1024*1024){"Лимит загрузки или места"}
                                out.write(buf,0,n)
                                if(len>0){val progress=(total*99/len).toInt().coerceIn(0,99);if(progress!=last){last=progress;status("CTC · "+progress+"%")}}
                            }
                        }}
                        require(CtcDownloadPolicy.sizeAllowed(total,len,m.maxBytes)){"Неполная загрузка"}
                        complete=true;break
                    }finally{conn.disconnect()}
                }
                check(complete){"Слишком много перенаправлений"}
            }
            status("Проверка SHA-256…")
            require(VerifiedDownload.matches(tmp,m.sha)){"Неверная контрольная сумма CTC"}
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            java.nio.file.Files.move(tmp.toPath(),file(c,m).toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE,java.nio.file.StandardCopyOption.REPLACE_EXISTING)
            status("CTC · 100%")
        }finally{tmp.delete()}
    }
    private fun ids(word:String,m:Model):IntArray?{
        val text=if(m.lang=="ru")word.lowercase(Locale.ROOT) else word.uppercase(Locale.ROOT)
        val out=ArrayList<Int>()
        for(ch in text){
            if(m.lang=="ru"&&ch=='-'){out.add(5);continue}
            // Curly apostrophes occur in English lyric files. Retain the
            // original displayed text while mapping the acoustic token.
            if(m.lang=="en"&&(ch=='’'||ch=='‘')){out.add(m.chars.indexOf('\'')+5);continue}
            val i=m.chars.indexOf(ch)
            if(i>=0)out.add(i+if(m.lang=="ru")6 else 5)
            else if(ch.isLetterOrDigit())return null
        }
        return out.takeIf{it.isNotEmpty()}?.toIntArray()
    }
    private data class Planned(val window:LyricSync.RefinementWindow,val tokens:List<IntArray>)
    private fun planned(raw:String,duration:Long,m:Model):List<Planned> =
        LyricSync.refinementWindows(raw,duration).mapNotNull{window->
            val tokens=window.words.mapNotNull{ids(it,m)}
            if(tokens.size==window.words.size)Planned(window,tokens)else null
        }
    fun hasWindows(raw:String,duration:Long,m:Model)=planned(raw,duration,m).isNotEmpty()
    fun refine(c:Context,m:Model,uri:Uri,stem:StemEngine.Bundle?,raw:String,duration:Long,status:(String)->Unit):LyricSync.Enriched?{
        if(Thread.currentThread().isInterrupted)throw InterruptedException()
        if(!hasWindows(raw,duration,m))return null
        memory(c,m);val model=file(c,m);require(model.isFile&&VerifiedDownload.matches(model,m.sha)){"Импортируйте проверенную модель CTC"}
        val tmp=if(stem==null)File.createTempFile("ctc-",".pcm",c.cacheDir)else null
        val measured=ArrayList<LyricSync.MeasuredWord>()
        try{
            if(tmp!=null){status("Декодирование аудио…");StemEngine.decode(c,uri,tmp)}
            val source=tmp?:File(stem!!.dir,"3.pcm")
            require(source.length() in 4..(900L*44100*4)&&source.length()%4==0L)
            val actual=source.length()/4*1000/44100
            require(abs(actual-duration)<=1000){"Длительность PCM не совпадает"}
            val windows=planned(raw,actual,m)
            if(windows.isEmpty())return null
            val env=OrtEnvironment.getEnvironment()
            OrtSession.SessionOptions().use{opts->
                opts.setIntraOpNumThreads(2);opts.setInterOpNumThreads(1);opts.setCPUArenaAllocator(false);opts.setMemoryPatternOptimization(false)
                env.createSession(model.absolutePath,opts).use{session->
                    require(session.inputNames.all{it=="input_values"||it=="attention_mask"}&&"input_values" in session.inputNames&&"logits" in session.outputNames)
                    val inputInfo=session.inputInfo.getValue("input_values").info as TensorInfo
                    val outputInfo=session.outputInfo.getValue("logits").info as TensorInfo
                    require(inputInfo.type==OnnxJavaType.FLOAT&&inputInfo.shape.size==2&&outputInfo.type==OnnxJavaType.FLOAT&&outputInfo.shape.size==3){"Несовместимый граф CTC"}
                    if("attention_mask" in session.inputNames){
                        val maskInfo=session.inputInfo.getValue("attention_mask").info as TensorInfo
                        require(maskInfo.type==OnnxJavaType.INT64&&maskInfo.shape.size==2){"Несовместимая маска CTC"}
                    }
                    RandomAccessFile(source,"r").use{pcm->
                        for((i,plan) in windows.withIndex()){
                            if(Thread.currentThread().isInterrupted)throw InterruptedException()
                            val words=plan.window.words;val tokenWords=plan.tokens
                            val start=plan.window.start;val end=plan.window.end
                            val beginFrame=start*44100/1000;val endFrame=end*44100/1000
                            val bytes=ByteArray(((endFrame-beginFrame)*4).toInt())
                            pcm.seek(beginFrame*4);pcm.readFully(bytes)
                            val values=FloatArray((bytes.size/4*16000L/44100+64).toInt());var size=0
                            SubtitleCore.mono16k(ByteArrayInputStream(bytes),adaptive=true){sample->if(size<values.size)values[size++]=sample/32768f}
                            if(size<400)continue
                            val input=values.copyOf(size);val mean=input.average();val variance=input.sumOf{(it-mean)*(it-mean)}/size
                            if(variance<1e-8)continue
                            for(j in input.indices)input[j]=((input[j]-mean)/sqrt(variance+1e-7)).toFloat()
                            val shape=longArrayOf(1,size.toLong())
                            OnnxTensor.createTensor(env,FloatBuffer.wrap(input),shape).use{audio->
                                fun run(mask:OnnxTensor?):CtcAcousticAlignment.Result?{
                                    val feeds=mutableMapOf("input_values" to audio);if(mask!=null)feeds["attention_mask"]=mask
                                    return session.run(feeds).use{out->
                                        val tensor=out.get("logits").orElseThrow{IllegalStateException("Нет акустических оценок")} as OnnxTensor
                                        val frames=1+(size-400)/320;val vocab=if(m.lang=="ru")39 else 32
                                        if(!tensor.info.shape.contentEquals(longArrayOf(1,frames.toLong(),vocab.toLong())))return@use null
                                        val b=tensor.floatBuffer
                                        if(b.remaining()!=frames*vocab)return@use null
                                        val logits=Array(frames){FloatArray(vocab).also{b.get(it)}}
                                        CtcAcousticAlignment.propose(logits,tokenWords)
                                    }
                                }
                                val result=if("attention_mask" in session.inputNames)OnnxTensor.createTensor(env,LongBuffer.wrap(LongArray(size){1L}),shape).use{run(it)}else run(null)
                                if(result!=null){
                                    val times=result.words.map{start+(it.start*320L+199)*1000/16000}
                                    if(times.first()-start<=1500&&times.last()<end&&times.zipWithNext().all{(a,b)->a<b})for(k in words.indices)measured.add(LyricSync.MeasuredWord(times[k],words[k]))
                                }
                            }
                            status("CTC · строка "+(i+1)+"/"+windows.size)
                        }
                    }
                }
            }
            return LyricSync.enrich(raw,measured)
        }finally{tmp?.delete()}
    }
}
