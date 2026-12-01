package app.remix.player

import kotlin.math.roundToInt

/** Speed and pitch are handled by the playback/time-stretch engine, not the PCM effect chain. */
internal object AudioPassPolicy {
    fun needsEffects(bass:Float,room:Float,pan:Float,drive:Float,muffled:Float):Boolean=
        bass!=0f||room!=0f||pan!=0f||drive!=0f||muffled!=0f

    fun directOffline(speed:Float,pitch:Float):Boolean=speed==1f&&pitch==1f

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
