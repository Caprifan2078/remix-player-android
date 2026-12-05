package app.remix.player

import androidx.media3.common.C
import androidx.media3.common.Format
import androidx.media3.common.MimeTypes
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.audio.AudioSink
import androidx.media3.exoplayer.audio.ForwardingAudioSink
import androidx.media3.extractor.metadata.id3.TextInformationFrame
import androidx.media3.extractor.metadata.flac.VorbisComment
import java.nio.ByteBuffer

/** Configure is called for decoded output formats, not the UI's current media item.
 * Each decoder owns its own gain and pending PCM buffer; transport volume stays separate. */
@UnstableApi
@Suppress("DEPRECATION")
internal class ReplayGainSink(delegate:AudioSink):ForwardingAudioSink(delegate){
    private val buffer=ReplayGainCore.Buffer()
    private var pcm:ReplayGainCore.Pcm?=null
    private var channels=0
    private var track:Double?=null
    private var album:Double?=null
    override fun configure(inputFormat:Format,specifiedBufferSize:Int,outputChannels:IntArray?){
        super.configure(inputFormat,specifiedBufferSize,outputChannels)
        pcm=if(inputFormat.sampleMimeType==MimeTypes.AUDIO_RAW)when(inputFormat.pcmEncoding){
            C.ENCODING_PCM_16BIT->ReplayGainCore.Pcm.S16
            C.ENCODING_PCM_24BIT->ReplayGainCore.Pcm.S24
            C.ENCODING_PCM_32BIT->ReplayGainCore.Pcm.S32
            C.ENCODING_PCM_FLOAT->ReplayGainCore.Pcm.F32
            else->null
        }else null
        channels=inputFormat.channelCount
        val metadata=inputFormat.metadata
        val entries=sequence<Pair<String,String>>{
            if(metadata!=null&&metadata.length()<=4096)for(i in 0 until metadata.length())when(val e=metadata.get(i)){
                is TextInformationFrame->if(e.id=="TXXX"||e.id=="TXX")e.description?.let{key->for(value in e.values)yield(key to value)}
                is VorbisComment->yield(e.key to e.value)
            }
        }.asIterable()
        val tags=ReplayGainCore.parse(entries)
        track=ReplayGainCore.multiplier(tags,ReplayGainCore.Mode.TRACK)
        album=ReplayGainCore.multiplier(tags,ReplayGainCore.Mode.ALBUM)
    }
    override fun handleBuffer(input:ByteBuffer,presentationTimeUs:Long,encodedAccessUnitCount:Int):Boolean{
        val gain=when(ReplayGainSettings.mode){ReplayGainCore.Mode.OFF->null;ReplayGainCore.Mode.TRACK->track;ReplayGainCore.Mode.ALBUM->album}
        return buffer.handle(input,gain,pcm,channels){super.handleBuffer(it,presentationTimeUs,encodedAccessUnitCount)}
    }
    override fun flush(){super.flush();buffer.clear()}
    override fun reset(){super.reset();buffer.clear(true);pcm=null;track=null;album=null;channels=0}
    override fun release(){super.release();buffer.clear(true);pcm=null;track=null;album=null;channels=0}
}
