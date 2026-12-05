package androidx.media3.exoplayer.audio
import androidx.media3.common.Format
import java.nio.ByteBuffer
interface AudioSink{
    fun configure(inputFormat:Format,specifiedBufferSize:Int,outputChannels:IntArray?)
    fun handleBuffer(buffer:ByteBuffer,presentationTimeUs:Long,encodedAccessUnitCount:Int):Boolean
    fun flush();fun reset();fun release();fun setVolume(volume:Float)
}
open class ForwardingAudioSink(private val sink:AudioSink):AudioSink by sink
