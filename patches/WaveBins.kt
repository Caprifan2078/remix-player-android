package app.remix.player
import java.nio.ByteBuffer
import kotlin.math.*
/** Exact sample peaks per timeline bin. No FFT, models, or per-frame allocation. */
internal class WaveBins(private val durationUs:Long,private val rate:Int,private val bins:Int=160){
    init{require(durationUs in 1..900_000_000L&&rate in 8000..384000&&bins in 16..512)}
    private val total=(durationUs*rate+999999)/1000000
    private val peaks=FloatArray(bins)
    private val coverage=LongArray(bins)
    private var end=0L
    private var previousStart=-1L
    private var ordered=true
    private var shorts:ShortArray?=null
    private var floats:FloatArray?=null
    fun add(buffer:ByteBuffer,channels:Int,floatPcm:Boolean,ptsUs:Long){
        require(channels in 1..8&&ptsUs in -900_000_000L..1_000_000_000L)
        val bytes=if(floatPcm)4 else 2
        val frameBytes=channels*bytes
        var frame=(ptsUs.toDouble()*rate/1000000).roundToLong()
        var remaining=buffer.remaining()/frameBytes
        if(frame<0){val skip=minOf(-frame,remaining.toLong()).toInt();buffer.position(buffer.position()+skip*frameBytes);frame+=skip;remaining-=skip}
        if(remaining<=0||frame>=total)return
        if(frame<previousStart)ordered=false
        previousStart=frame
        // One typed view per PCM buffer, rather than JNI/direct-buffer access for every sample.
        val shortView=if(floatPcm)null else buffer.asShortBuffer()
        val floatView=if(floatPcm)buffer.asFloatBuffer()else null
        while(remaining>0&&frame<total){
            val index=(frame*bins/total).toInt().coerceIn(0,bins-1)
            val boundary=((index+1L)*total+bins-1)/bins
            val n=minOf(remaining.toLong(),boundary-frame,total-frame).toInt()
            if(n<=0)break
            var peak=peaks[index]
            val samples=n*channels
            if(floatPcm){
                val scratch=floats?:FloatArray(8192).also{floats=it}
                floatView!!.get(scratch,0,samples)
                for(k in 0 until samples){val v=abs(scratch[k]);if(v.isFinite()&&v>peak)peak=v.coerceAtMost(1f)}
            }else{
                val scratch=shorts?:ShortArray(8192).also{shorts=it}
                shortView!!.get(scratch,0,samples)
                var pcmPeak=0
                for(k in 0 until samples){val v=abs(scratch[k].toInt());if(v>pcmPeak)pcmPeak=v}
                peak=maxOf(peak,pcmPeak/32768f)
            }
            buffer.position(buffer.position()+samples*bytes)
            peaks[index]=peak;val next=frame+n;coverage[index]+=(next-maxOf(end,frame)).coerceAtLeast(0);end=maxOf(end,next);frame=next;remaining-=n
        }
    }
    private fun full(i:Int):Boolean {
        val start=(i.toLong()*total+bins-1)/bins
        val stop=((i+1L)*total+bins-1)/bins
        return stop>start&&coverage[i]==stop-start
    }
    // Unknown bins stay NaN in previews; complete cache entries never contain NaN.
    fun preview():Pair<FloatArray,Int>?{
        if(!ordered)return null
        val ready=(bins-1 downTo 0).firstOrNull(::full)?.plus(1)?:return null
        return FloatArray(bins){i->if(full(i))peaks[i] else Float.NaN} to ready
    }
    fun finish():FloatArray?=if(ordered&&(0 until bins).all(::full))peaks.copyOf()else null
}

/** Keep a second decoder away from the main player's initial buffering.
 * Cached peaks are handled before this gate. Time is monotonic and supplied by caller. */
internal class WaveDecodeGate {
    private var id:String?=null
    private var since:Long?=null
    fun reset(){id=null;since=null}
    fun allow(track:String,ready:Boolean,wantsPlay:Boolean,playing:Boolean,now:Long):Boolean{
        if(id!=track){id=track;since=null}
        if(!ready||(wantsPlay&&!playing)){since=null;return false}
        if(!wantsPlay){since=null;return true}
        val start=since
        if(start==null||now<start){since=now;return false}
        return now-start>=250L
    }
}
