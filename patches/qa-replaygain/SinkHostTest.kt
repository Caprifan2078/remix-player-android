package app.remix.player
import androidx.media3.common.*
import androidx.media3.exoplayer.audio.AudioSink
import androidx.media3.extractor.metadata.id3.TextInformationFrame
import androidx.media3.extractor.metadata.flac.VorbisComment
import java.nio.*

private class Fake:AudioSink{
    var gain=1f;var partial=false;var bytes=mutableListOf<Short>();var current:ByteBuffer?=null
    override fun configure(inputFormat:Format,specifiedBufferSize:Int,outputChannels:IntArray?){}
    override fun handleBuffer(buffer:ByteBuffer,presentationTimeUs:Long,encodedAccessUnitCount:Int):Boolean{
        check(buffer.order()==ByteOrder.LITTLE_ENDIAN)
        if(current!=null)check(current===buffer)
        val n=if(partial)minOf(1,buffer.remaining()/2)else buffer.remaining()/2
        repeat(n){bytes.add(buffer.short)}
        val done=!buffer.hasRemaining();current=if(done)null else buffer;return done
    }
    override fun flush(){current=null};override fun reset(){flush()};override fun release(){flush()}
    override fun setVolume(volume:Float){gain=volume}
}
fun main(){
    val key="REPLAYGAIN_TRACK_GAIN";val peak="REPLAYGAIN_TRACK_PEAK"
    fun format(metadata:Metadata?=null,mime:String=MimeTypes.AUDIO_RAW)=Format(mime,C.ENCODING_PCM_16BIT,1,metadata)
    val a=format(Metadata(TextInformationFrame("TXXX",key,listOf("-6.0206 dB")),TextInformationFrame("TXXX",peak,listOf("0.5"))))
    val b=format(Metadata(VorbisComment(key,"+6.0206 dB"),VorbisComment(peak,"0.5"),VorbisComment("REPLAYGAIN_ALBUM_GAIN","0"),VorbisComment("REPLAYGAIN_ALBUM_PEAK","0.5")))
    val f=Fake();val s=ReplayGainSink(f);val g=Fake();val t=ReplayGainSink(g)
    fun buffer()=ByteBuffer.allocateDirect(6).order(ByteOrder.LITTLE_ENDIAN).putShort(10000).putShort(-10000).putShort(10000).apply{flip()}.asReadOnlyBuffer().order(ByteOrder.LITTLE_ENDIAN)
    fun checkPlay(sink:ReplayGainSink,d:Fake,expected:Int){d.bytes.clear();val pcm=buffer();while(!sink.handleBuffer(pcm,0L,1)){};check(d.bytes==listOf(expected.toShort(),(-expected).toShort(),expected.toShort())){"$expected != ${d.bytes}"}}
    s.configure(a,0,null);t.configure(b,0,null)
    ReplayGainSettings.mode=ReplayGainCore.Mode.OFF;checkPlay(s,f,10000)
    ReplayGainSettings.mode=ReplayGainCore.Mode.TRACK;checkPlay(s,f,5000);checkPlay(t,g,17825)
    s.setVolume(.25f);check(f.gain==.25f);checkPlay(s,f,5000);check(g.gain==1f)
    f.partial=true;f.bytes.clear();val input=buffer();check(!s.handleBuffer(input,0,1));check(input.position()==2)
    ReplayGainSettings.mode=ReplayGainCore.Mode.OFF;while(!s.handleBuffer(input,0,1)){}
    check(f.bytes==listOf<Short>(5000,-5000,5000));checkPlay(s,f,10000)
    f.bytes.clear();val off=buffer();check(!s.handleBuffer(off,0,1));ReplayGainSettings.mode=ReplayGainCore.Mode.TRACK;while(!s.handleBuffer(off,0,1)){}
    check(f.bytes==listOf<Short>(10000,-10000,10000));checkPlay(s,f,5000)
    s.configure(b,0,null);checkPlay(s,f,17825)
    ReplayGainSettings.mode=ReplayGainCore.Mode.ALBUM;checkPlay(s,f,10000)
    s.configure(format(),0,null);checkPlay(s,f,10000)
    s.configure(format(a.metadata,"audio/mpeg"),0,null);checkPlay(s,f,10000)
    ReplayGainSettings.mode=ReplayGainCore.Mode.TRACK;s.configure(a,0,null);val flush=buffer();check(!s.handleBuffer(flush,0,1));s.flush();checkPlay(s,f,5000)
    s.reset();checkPlay(s,f,10000);s.release();t.release();ReplayGainSettings.mode=ReplayGainCore.Mode.OFF
    println("PASS: actual adapter against Media3 boundary stubs; independent decoders, ID3/Vorbis, partial-write toggles, no tag carryover, flush/reset, volume independence")
}
