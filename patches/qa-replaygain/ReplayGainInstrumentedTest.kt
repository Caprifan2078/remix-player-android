package app.remix.player

import android.content.Context
import android.net.Uri
import android.os.SystemClock
import androidx.media3.common.*
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.DefaultRenderersFactory
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.audio.*
import androidx.media3.extractor.metadata.id3.TextInformationFrame
import androidx.media3.extractor.metadata.vorbis.VorbisComment
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Test
import org.junit.runner.RunWith
import java.io.*
import java.nio.*
import java.util.concurrent.ConcurrentHashMap
import kotlin.math.*

@RunWith(AndroidJUnit4::class)
@UnstableApi
class ReplayGainInstrumentedTest {
    private val inst=InstrumentationRegistry.getInstrumentation()
    private fun main(block:()->Unit)=inst.runOnMainSync{block()}
    private fun tags(track:String,album:String)=listOf("REPLAYGAIN_TRACK_GAIN" to track,"REPLAYGAIN_TRACK_PEAK" to "0.25","REPLAYGAIN_ALBUM_GAIN" to album,"REPLAYGAIN_ALBUM_PEAK" to "0.25")
    private fun makeMp3(wav:File,out:File,tags:List<Pair<String,String>>){
        val frames=ByteArrayOutputStream();val d=DataOutputStream(frames)
        for((k,v) in tags){val body=("\u0000"+k+"\u0000"+v).toByteArray(Charsets.ISO_8859_1);d.writeBytes("TXXX");d.writeInt(body.size);d.writeShort(0);d.write(body)}
        val bytes=frames.toByteArray();val n=bytes.size
        out.outputStream().buffered().use{output->
            output.write(byteArrayOf(73,68,51,3,0,0));for(shift in listOf(21,14,7,0))output.write((n shr shift) and 127);output.write(bytes)
            wav.inputStream().buffered().use{Mp3Export.encode(it,output,128)}
        }
    }
    private fun makeFlac(wav:File,out:File,tags:List<Pair<String,String>>){
        val raw=ByteArrayOutputStream();wav.inputStream().buffered().use{FlacExport.encode(it,raw)}
        val audio=raw.toByteArray();check(audio[4]==0x80.toByte());audio[4]=0
        val comment=ByteArrayOutputStream();val d=DataOutputStream(comment)
        fun field(s:String){val b=s.toByteArray(Charsets.UTF_8);d.writeInt(Integer.reverseBytes(b.size));d.write(b)}
        field("QA fixture");d.writeInt(Integer.reverseBytes(tags.size));for((k,v) in tags)field("$k=$v")
        val bytes=comment.toByteArray();out.outputStream().buffered().use{o->o.write(audio,0,42);o.write(0x84);o.write(bytes.size shr 16);o.write(bytes.size shr 8);o.write(bytes.size);o.write(bytes);o.write(audio,42,audio.size-42)}
    }
    private class Record(delegate:AudioSink,private val peaks:ConcurrentHashMap<String,Double>):ForwardingAudioSink(delegate){
        private var key="none";private var encoding=0
        override fun configure(inputFormat:Format,specifiedBufferSize:Int,outputChannels:IntArray?){
            super.configure(inputFormat,specifiedBufferSize,outputChannels);key="none";encoding=inputFormat.pcmEncoding
            inputFormat.metadata?.let{m->for(i in 0 until m.length())when(val e=m.get(i)){
                is TextInformationFrame->if(e.description=="REPLAYGAIN_TRACK_GAIN")key="mp3"
                is VorbisComment->if(e.key=="REPLAYGAIN_TRACK_GAIN")key="flac"
            }}
        }
        override fun handleBuffer(buffer:ByteBuffer,presentationTimeUs:Long,encodedAccessUnitCount:Int):Boolean{
            val b=buffer.duplicate().order(ByteOrder.LITTLE_ENDIAN);var peak=0.0
            when(encoding){
                C.ENCODING_PCM_16BIT->while(b.remaining()>=2)peak=max(peak,abs(b.short.toInt())/32768.0)
                C.ENCODING_PCM_24BIT->while(b.remaining()>=3){val v=(b.get().toInt() and 255) or ((b.get().toInt() and 255) shl 8) or (b.get().toInt() shl 16);peak=max(peak,abs(v)/8388608.0)}
                C.ENCODING_PCM_32BIT->while(b.remaining()>=4)peak=max(peak,abs(b.int.toDouble())/2147483648.0)
                C.ENCODING_PCM_FLOAT->while(b.remaining()>=4)peak=max(peak,abs(b.float.toDouble()))
                else->error("Unexpected output encoding $encoding")
            }
            peaks.merge(key,peak){a,v->maxOf(a,v)}
            return super.handleBuffer(buffer,presentationTimeUs,encodedAccessUnitCount)
        }
    }
    @Test fun taggedMp3FlacAndUntaggedWavUseIndependentPlaybackGain(){
        val c=inst.targetContext;val dir=File(c.cacheDir,"qa-replaygain-${System.nanoTime()}").apply{mkdirs()}
        val wav=File(dir,"plain.wav");val mp3=File(dir,"quiet.mp3");val flac=File(dir,"loud.flac");val previous=ReplayGainSettings.mode
        try{
            wav.outputStream().buffered().use{out->StemCore.header(out,44100);repeat(44100){i->val v=(4000*sin(2*PI*i*440/44100)).roundToInt().toShort();StemCore.writeShort(out,v);StemCore.writeShort(out,(-v.toInt()).toShort())}}
            makeMp3(wav,mp3,tags("-6.0206 dB","+6.0206 dB"));makeFlac(wav,flac,tags("+6.0206 dB","-6.0206 dB"))
            fun play(mode:ReplayGainCore.Mode):Map<String,Double>{
                val peaks=ConcurrentHashMap<String,Double>();lateinit var p:ExoPlayer
                main{
                    ReplayGainSettings.mode=mode
                    val factory=object:DefaultRenderersFactory(c){
                        override fun buildAudioSink(context:Context,enableFloatOutput:Boolean,enableAudioTrackPlaybackParams:Boolean):AudioSink = ReplayGainSink(Record(DefaultAudioSink.Builder(context).setEnableFloatOutput(false).setEnableAudioTrackPlaybackParams(false).build(),peaks))
                    }
                    p=ExoPlayer.Builder(c,factory).setLoadControl(playbackLoadControl(false)).build()
                    p.volume=0f;p.setMediaItems(listOf(mp3,flac,wav).map{MediaItem.fromUri(Uri.fromFile(it))});p.prepare();p.play()
                }
                try{
                    val end=SystemClock.elapsedRealtime()+30000;var done=false
                    while(!done&&SystemClock.elapsedRealtime()<end){main{check(p.playerError==null){p.playerError.toString()};done=p.playbackState==Player.STATE_ENDED};if(!done)SystemClock.sleep(50)}
                    check(done){"Tagged playback timeout: $mode"}
                }finally{main{p.release()}}
                check(peaks.keys==setOf("mp3","flac","none")&&peaks.values.all{it>.01&&it.isFinite()}){"Missing decoded source metadata: $peaks"}
                return peaks.toMap()
            }
            val off=play(ReplayGainCore.Mode.OFF);val track=play(ReplayGainCore.Mode.TRACK);val album=play(ReplayGainCore.Mode.ALBUM)
            fun ratio(values:Map<String,Double>,key:String,expected:Double){val actual=values.getValue(key)/off.getValue(key);check(abs(actual-expected)<.025){"$key expected $expected got $actual; off=$off mode=$values"}}
            ratio(track,"mp3",.5);ratio(track,"flac",2.0);ratio(track,"none",1.0)
            ratio(album,"mp3",2.0);ratio(album,"flac",.5);ratio(album,"none",1.0)
        }finally{ReplayGainSettings.mode=previous;dir.deleteRecursively()}
    }
}
