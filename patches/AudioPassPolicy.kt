package app.remix.player

import kotlin.math.roundToInt

/** Speed and pitch are handled by the playback/time-stretch engine, not the PCM effect chain. */
internal object AudioPassPolicy {
    fun needsEffects(bass:Float,room:Float,pan:Float,drive:Float,muffled:Float):Boolean=
        bass!=0f||room!=0f||pan!=0f||drive!=0f||muffled!=0f

    fun directOffline(speed:Float,pitch:Float):Boolean=speed==1f&&pitch==1f

    /** Short sample-rate-aware transition, no allocation or trigonometry per sample. */
    fun fadeFrames(rate:Int):Int=(rate.coerceIn(8000,384000)/100).coerceAtLeast(1)
    fun fadeWeight(remaining:Int,total:Int):Float=
        if(total<=0)1f else 1f-remaining.coerceIn(0,total).toFloat()/total
    fun blend(old:Float,next:Float,weight:Float):Float {
        val x=if(old.isFinite())old else 0f
        val y=if(next.isFinite())next else 0f
        val w=if(weight.isNaN())0f else weight.coerceIn(0f,1f)
        if(w==0f)return x
        if(w==1f)return y
        val result=x+(y-x)*w
        return if(result.isFinite())result else (x.toDouble()+(y.toDouble()-x.toDouble())*w).toFloat()
    }

    /** PCM boundary: silence invalid DSP output instead of throwing on NaN. */
    fun pcm16(sample:Float):Short {
        if(!sample.isFinite())return 0
        return (sample.coerceIn(-1f,1f)*32768f).roundToInt().coerceIn(-32768,32767).toShort()
    }

    // Conservative sample-peak margin for an active EQ. Not true-peak or LUFS.
    const val EQ_CEILING=0.8912509f // -1 dBFS
    fun eqPeakGain(peak:Float):Float=when{
        !peak.isFinite()||peak<0f->0f
        peak<=EQ_CEILING->1f
        else->EQ_CEILING/peak
    }
}
