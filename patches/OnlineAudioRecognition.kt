package app.remix.player

import android.content.Context
import android.media.AudioFormat
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.net.Uri
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.UUID
import org.json.JSONObject

/** Explicit opt-in identification, not transcription. One bounded audio excerpt per request.
 * No token persistence, audio cache, redirects, silent retry or metadata overwrite. */
internal object OnlineAudioRecognition {
    const val CLIP_SECONDS=10
    private const val MAX_WAV=4_000_000
    data class Hit(val title:String,val artist:String,val album:String,val timecode:String)
    fun validToken(token:String)=token.length in 6..200&&token.all{it in 'a'..'z'||it in 'A'..'Z'||it in '0'..'9'||it=='_'||it=='-'}
    fun parse(raw:String):Hit?{
        require(raw.length<=262144)
        val root=JSONObject(raw)
        if(root.optString("status")!="success")throw IOException("AudD: ошибка сервиса "+(root.optJSONObject("error")?.optInt("error_code",-1)?:-1))
        if(root.isNull("result"))return null
        val row=root.optJSONObject("result")?:throw IOException("AudD: некорректный ответ")
        val title=row.optString("title").trim().take(300)
        val artist=row.optString("artist").trim().take(300)
        if(title.isBlank()||artist.isBlank())return null
        return Hit(title,artist,row.optString("album").take(300),row.optString("timecode").take(30))
    }
    fun wav(pcm:ByteArray,rate:Int):ByteArray{
        require(rate in 8000..192000&&pcm.size in 2..rate*CLIP_SECONDS*2&&pcm.size%2==0)
        val output=ByteArray(44+pcm.size)
        pcm.copyInto(output,44)
        writeHeader(output,pcm.size,rate)
        return output
    }
    private fun writeHeader(output:ByteArray,size:Int,rate:Int){
        require(size>=2&&size%2==0&&size<=output.size-44)
        ByteBuffer.wrap(output).order(ByteOrder.LITTLE_ENDIAN).apply{
            put("RIFF".toByteArray(Charsets.US_ASCII));putInt(36+size)
            put("WAVEfmt ".toByteArray(Charsets.US_ASCII));putInt(16);putShort(1);putShort(1)
            putInt(rate);putInt(rate*2);putShort(2);putShort(16)
            put("data".toByteArray(Charsets.US_ASCII));putInt(size)
        }
    }
    private fun checkRunning(){if(Thread.currentThread().isInterrupted)throw InterruptedException("Распознавание отменено")}
    /** Decode only the selected ten-second window, without disturbing the playback session. */
    fun extractClip(context:Context,uri:Uri,positionMs:Long):ByteArray{
        require(positionMs in 0..86_400_000)
        val extractor=MediaExtractor()
        var codec:MediaCodec?=null
        try{
            extractor.setDataSource(context,uri,null)
            val index=(0 until extractor.trackCount).firstOrNull{extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME)?.startsWith("audio/")==true}
                ?:throw IOException("В файле нет аудиодорожки")
            val inputFormat=extractor.getTrackFormat(index)
            val mime=inputFormat.getString(MediaFormat.KEY_MIME)?:throw IOException("Неизвестный формат")
            val duration=if(inputFormat.containsKey(MediaFormat.KEY_DURATION))inputFormat.getLong(MediaFormat.KEY_DURATION)else 0L
            val startUs=(positionMs*1000L).let{if(duration>0)it.coerceAtMost((duration-CLIP_SECONDS*1_000_000L).coerceAtLeast(0))else it}
            extractor.selectTrack(index)
            if(startUs>0)extractor.seekTo(startUs,MediaExtractor.SEEK_TO_PREVIOUS_SYNC)
            var pcm=ByteArray(0)
            var written=0
            var rate=0;var channels=0;var encoding=AudioFormat.ENCODING_PCM_16BIT
            fun setFormat(f:MediaFormat){
                val newRate=f.getInteger(MediaFormat.KEY_SAMPLE_RATE)
                val newChannels=f.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
                val newEncoding=if(f.containsKey(MediaFormat.KEY_PCM_ENCODING))f.getInteger(MediaFormat.KEY_PCM_ENCODING)else AudioFormat.ENCODING_PCM_16BIT
                if(newRate !in 8000..192000||newChannels !in 1..8||newEncoding!=AudioFormat.ENCODING_PCM_16BIT)throw IOException("Неподдерживаемый PCM формат")
                if(written>0&&(newRate!=rate||newChannels!=channels||newEncoding!=encoding))throw IOException("Аудиоформат изменился")
                if(pcm.size!=44+newRate*CLIP_SECONDS*2)pcm=ByteArray(44+newRate*CLIP_SECONDS*2)
                rate=newRate;channels=newChannels;encoding=newEncoding
            }
            fun consume(buffer:ByteBuffer,offset:Int,size:Int,pts:Long){
                if(size<=0||rate<=0||channels<=0)return
                if(offset<0||offset.toLong()+size>buffer.capacity())throw IOException("Некорректный аудиобуфер")
                val b=buffer.duplicate().order(ByteOrder.LITTLE_ENDIAN)
                b.clear();b.position(offset);b.limit(offset+size)
                val frames=size/(channels*2)
                val skip=if(pts>=startUs)0 else (((startUs-pts)*rate+999999)/1_000_000L).coerceIn(0,frames.toLong()).toInt()
                b.position(offset+skip*channels*2)
                for(i in skip until frames){
                    if(i%4096==0)checkRunning()
                    if(written>=rate*CLIP_SECONDS*2)break
                    var sum=0
                    repeat(channels){sum+=b.short.toInt()}
                    val value=sum/channels
                    pcm[44+written++]=value.toByte();pcm[44+written++]=(value shr 8).toByte()
                }
            }
            val end=android.os.SystemClock.elapsedRealtime()+25_000L
            fun checkBudget(){checkRunning();if(android.os.SystemClock.elapsedRealtime()>end)throw IOException("Не удалось быстро прочитать фрагмент")}
            if(mime=="audio/raw"){
                setFormat(inputFormat)
                val buffer=ByteBuffer.allocate(256*1024)
                while(written<rate*CLIP_SECONDS*2){
                    checkBudget();buffer.clear()
                    val time=extractor.sampleTime
                    if(time<0||time>=startUs+(CLIP_SECONDS+1)*1_000_000L)break
                    val n=extractor.readSampleData(buffer,0)
                    if(n<0)break
                    consume(buffer,0,n,time)
                    if(!extractor.advance())break
                }
            }else{
                val d=MediaCodec.createDecoderByType(mime);codec=d
                inputFormat.setInteger(MediaFormat.KEY_PCM_ENCODING,AudioFormat.ENCODING_PCM_16BIT)
                d.configure(inputFormat,null,null,0);d.start()
                var inputEnded=false;var outputEnded=false
                val info=MediaCodec.BufferInfo()
                while(!outputEnded&&(rate==0||written<rate*CLIP_SECONDS*2)){
                    checkBudget()
                    if(!inputEnded){
                        val i=d.dequeueInputBuffer(10_000)
                        if(i>=0){
                            val b=d.getInputBuffer(i)?:throw IOException("Нет буфера декодера");b.clear()
                            val pts=extractor.sampleTime
                            val n=if(pts<0||pts>=startUs+(CLIP_SECONDS+1)*1_000_000L)-1 else extractor.readSampleData(b,0)
                            if(n<0){d.queueInputBuffer(i,0,0,0,MediaCodec.BUFFER_FLAG_END_OF_STREAM);inputEnded=true}
                            else{d.queueInputBuffer(i,0,n,pts,0);extractor.advance()}
                        }
                    }
                    val out=d.dequeueOutputBuffer(info,10_000)
                    if(out==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED)setFormat(d.outputFormat)
                    else if(out>=0){
                        try{
                            if(rate==0)setFormat(d.outputFormat)
                            if(info.size>0&&(info.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0)d.getOutputBuffer(out)?.let{consume(it,info.offset,info.size,info.presentationTimeUs)}
                            outputEnded=(info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0
                        }finally{d.releaseOutputBuffer(out,false)}
                    }
                }
            }
            if(rate<=0||written<rate*2)throw IOException("Слишком короткий аудиофрагмент")
            writeHeader(pcm,written,rate)
            return if(pcm.size==44+written)pcm else pcm.copyOf(44+written)
        }finally{
            codec?.let{runCatching{it.stop()};runCatching{it.release()}}
            extractor.release()
        }
    }
    /** The user's token and just the generated WAV are sent to the documented fixed endpoint. */
    fun recognize(wav:ByteArray,token:String):Hit?{
        require(validToken(token)&&wav.size in 46..MAX_WAV)
        val boundary="Remix"+UUID.randomUUID().toString().replace("-","")
        val prefix=("--$boundary\r\nContent-Disposition: form-data; name=\"api_token\"\r\n\r\n$token\r\n"+
            "--$boundary\r\nContent-Disposition: form-data; name=\"file\"; filename=\"clip.wav\"\r\nContent-Type: audio/wav\r\n\r\n").toByteArray(Charsets.UTF_8)
        val suffix="\r\n--$boundary--\r\n".toByteArray(Charsets.UTF_8)
        val c=URL("https://api.audd.io/").openConnection() as HttpURLConnection
        try{
            checkRunning();c.requestMethod="POST";c.doOutput=true;c.instanceFollowRedirects=false
            c.connectTimeout=7000;c.readTimeout=15000
            c.setRequestProperty("Content-Type","multipart/form-data; boundary=$boundary")
            c.setRequestProperty("Accept","application/json")
            c.setFixedLengthStreamingMode(prefix.size+wav.size+suffix.size)
            c.outputStream.use{out->out.write(prefix);checkRunning();out.write(wav);out.write(suffix)}
            if(c.responseCode!=200)throw IOException("AudD: HTTP "+c.responseCode)
            val raw=c.inputStream.use{input->val out=ByteArrayOutputStream();val b=ByteArray(4096);while(true){checkRunning();val n=input.read(b);if(n<0)break;if(out.size()+n>262144)throw IOException("Ответ слишком большой");out.write(b,0,n)};out.toString("UTF-8")}
            return parse(raw)
        }finally{prefix.fill(0);c.disconnect()}
    }
}
