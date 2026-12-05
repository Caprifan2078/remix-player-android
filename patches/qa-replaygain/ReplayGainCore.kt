package app.remix.player

import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.Locale
import kotlin.math.*

/** ReplayGain 1.0 metadata. No loudness estimation or true-peak claim. */
internal object ReplayGainCore {
    enum class Mode(val label:String){OFF("Выключено"),TRACK("По песне"),ALBUM("По альбому")}
    data class Tags(val trackGain:Double?=null,val trackPeak:Double?=null,val albumGain:Double?=null,val albumPeak:Double?=null)
    val ceiling=10.0.pow(-1.0/20.0)
    private val gainPattern=Regex("[+-]?(?:[0-9]+(?:\\.[0-9]+)?|\\.[0-9]+)(?:\\s*dB)?",RegexOption.IGNORE_CASE)
    private val peakPattern=Regex("(?:[0-9]+(?:\\.[0-9]+)?|\\.[0-9]+)")
    private val keys=setOf("REPLAYGAIN_TRACK_GAIN","REPLAYGAIN_TRACK_PEAK","REPLAYGAIN_ALBUM_GAIN","REPLAYGAIN_ALBUM_PEAK")
    fun mode(raw:String?)=Mode.entries.firstOrNull{it.name==raw}?:Mode.OFF
    fun parse(entries:Iterable<Pair<String,String>>):Tags {
        val values=HashMap<String,Double?>();var count=0
        for((rawKey,rawValue) in entries){
            if(++count>4096)return Tags()
            if(rawKey.length>64)continue
            val key=rawKey.uppercase(Locale.ROOT);if(key !in keys)continue
            val value=if(rawValue.length>64)null else {
                val raw=rawValue.trim()
                if(key.endsWith("_GAIN"))raw.takeIf{gainPattern.matches(it)}?.replace(Regex("\\s*dB$",RegexOption.IGNORE_CASE),"")?.toDoubleOrNull()?.takeIf{it.isFinite()&&it in -60.0..30.0}
                else raw.takeIf{peakPattern.matches(it)}?.toDoubleOrNull()?.takeIf{it.isFinite()&&it>0.0&&it<=16.0}
            }
            // Once conflicting/malformed, a field cannot be repaired by a later duplicate.
            if(key !in values)values[key]=value else if(values[key]!=value)values[key]=null
        }
        return Tags(values["REPLAYGAIN_TRACK_GAIN"],values["REPLAYGAIN_TRACK_PEAK"],values["REPLAYGAIN_ALBUM_GAIN"],values["REPLAYGAIN_ALBUM_PEAK"])
    }
    /** Null is exact bypass; no trusted gain is different from a valid 0 dB tag. */
    fun multiplier(tags:Tags,mode:Mode):Double? {
        if(mode==Mode.OFF)return null
        fun validGain(v:Double?)=v?.takeIf{it.isFinite()&&it in -60.0..30.0}
        val track=validGain(tags.trackGain);val album=validGain(tags.albumGain)
        val useTrack=if(mode==Mode.TRACK)track!=null else album==null&&track!=null
        val gain=(if(useTrack)track else album)?:return null
        val peak=(if(useTrack)tags.trackPeak else tags.albumPeak)?.takeIf{it.isFinite()&&it>0.0&&it<=16.0}
        // Missing/malformed peak: never boost. Album/track peaks must match selected gain.
        return minOf(10.0.pow(gain/20),if(peak==null)ceiling else ceiling/peak)
    }
    enum class Pcm(val bytes:Int,val scale:Double){S16(2,32768.0),S24(3,8388608.0),S32(4,2147483648.0),F32(4,1.0)}
    private fun sample(b:ByteBuffer,i:Int,pcm:Pcm):Double=when(pcm){
        Pcm.S16->b.getShort(i)/pcm.scale
        Pcm.S24->((b.get(i).toInt() and 255) or ((b.get(i+1).toInt() and 255) shl 8) or (b.get(i+2).toInt() shl 16))/pcm.scale
        Pcm.S32->b.getInt(i)/pcm.scale
        Pcm.F32->b.getFloat(i).toDouble().let{if(it.isFinite())it else 0.0}
    }
    private fun write(b:ByteBuffer,x:Double,pcm:Pcm){
        val v=x.coerceIn(-ceiling,ceiling)
        when(pcm){
            Pcm.S16->b.putShort((v*pcm.scale).roundToInt().toShort())
            Pcm.S24->{val n=(v*pcm.scale).roundToInt();b.put(n.toByte());b.put((n shr 8).toByte());b.put((n shr 16).toByte())}
            Pcm.S32->b.putInt((v*pcm.scale).roundToLong().toInt())
            Pcm.F32->b.putFloat(v.toFloat())
        }
    }
    /** Retain the same forwarded buffer across partial AudioSink writes. No source mutation. */
    internal class Buffer {
        private var original:ByteBuffer?=null
        private var forwarded:ByteBuffer?=null
        private var start=0
        private var staging:ByteBuffer?=null
        private val maxBytes=2*1024*1024
        fun clear(release:Boolean=false){original=null;forwarded=null;start=0;if(release)staging=null}
        fun handle(input:ByteBuffer,gain:Double?,pcm:Pcm?,channels:Int,consume:(ByteBuffer)->Boolean):Boolean{
            if(original==null){
                original=input;start=input.position();forwarded=input
                val count=input.remaining()
                if(gain!=null&&gain.isFinite()&&gain>0&&pcm!=null&&channels in 1..32&&count in 1..maxBytes&&count%(pcm.bytes*channels)==0&&input.order()==ByteOrder.LITTLE_ENDIAN){
                    var peak=0.0;var i=start
                    while(i<input.limit()){peak=max(peak,abs(sample(input,i,pcm)));i+=pcm.bytes}
                    val safe=if(peak>0)minOf(gain,ceiling/peak)else gain
                    val out=staging?.takeIf{it.capacity()>=count}?:ByteBuffer.allocateDirect(Integer.highestOneBit(count-1).let{if(it==0)1 else it*2}).order(ByteOrder.LITTLE_ENDIAN).also{staging=it}
                    out.clear();i=start
                    while(i<input.limit()){write(out,sample(input,i,pcm)*safe,pcm);i+=pcm.bytes}
                    out.flip();forwarded=out
                }
            }else check(original===input){"AudioSink changed an unconsumed buffer"}
            val out=checkNotNull(forwarded)
            var done=false
            try{done=consume(out);return done}finally{
                if(out!==input)input.position(start+out.position())
                if(done)clear()
            }
        }
    }
}

internal object ReplayGainSettings { @Volatile var mode=ReplayGainCore.Mode.OFF }
