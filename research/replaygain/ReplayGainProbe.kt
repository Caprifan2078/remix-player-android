package app.remix.player.research

import kotlin.math.pow
import kotlin.math.abs

/** Experimental metadata-only gain policy. Not wired to playback. */
object ReplayGainProbe {
    enum class Mode { OFF, TRACK, ALBUM }
    private val gainPattern=Regex("[+-]?(?:[0-9]+(?:\\.[0-9]+)?|\\.[0-9]+)(?:\\s*dB)?",RegexOption.IGNORE_CASE)
    private val peakPattern=Regex("(?:[0-9]+(?:\\.[0-9]+)?|\\.[0-9]+)")
    fun gain(raw:String?):Double?=raw?.takeIf{it.length<=64}?.trim()?.takeIf{gainPattern.matches(it)}
        ?.replace(Regex("\\s*dB$",RegexOption.IGNORE_CASE),"")?.toDoubleOrNull()?.takeIf{it.isFinite()&&it in -60.0..30.0}
    fun peak(raw:String?):Double?=raw?.takeIf{it.length<=64}?.trim()?.takeIf{peakPattern.matches(it)}
        ?.toDoubleOrNull()?.takeIf{it.isFinite()&&it>0.0&&it<=16.0}
    data class Tags(val trackGain:Double?,val trackPeak:Double?,val albumGain:Double?,val albumPeak:Double?)
    data class Result(val multiplier:Double,val limited:Boolean,val source:Mode)
    fun calculate(tags:Tags,mode:Mode,preamp:Double=0.0):Result {
        fun validGain(v:Double?)=v?.takeIf{it.isFinite()&&it in -60.0..30.0}
        fun validPeak(v:Double?)=v?.takeIf{it.isFinite()&&it>0.0&&it<=16.0}
        val track=validGain(tags.trackGain);val album=validGain(tags.albumGain)
        val selected=when(mode){Mode.OFF->Mode.OFF;Mode.TRACK->if(track!=null)Mode.TRACK else if(album!=null)Mode.ALBUM else Mode.OFF;Mode.ALBUM->if(album!=null)Mode.ALBUM else if(track!=null)Mode.TRACK else Mode.OFF}
        if(selected==Mode.OFF)return Result(1.0,false,Mode.OFF)
        val db=if(selected==Mode.TRACK)track!! else album!!
        // Never boost without a trusted matching peak; album mode uses album peak only.
        val measured=validPeak(if(selected==Mode.TRACK)tags.trackPeak else tags.albumPeak)
        val requested=10.0.pow((db+(preamp.takeIf{it.isFinite()}?:0.0).coerceIn(-12.0,12.0))/20.0)
        val ceiling=10.0.pow(-1.0/20.0)
        val maxGain=if(measured!=null)ceiling/measured else ceiling
        val multiplier=minOf(requested,maxGain)
        return Result(multiplier,multiplier<requested,selected)
    }
}

fun main(){
    val p=ReplayGainProbe
    check(p.gain(" +3.25 dB ")==3.25);check(p.gain("-7.5DB")==-7.5);check(p.gain(".5")==.5)
    for(v in listOf("NaN","Infinity","1e9","3,5 dB","+99 dB","--1","5 dB junk","1".repeat(65)))check(p.gain(v)==null)
    check(p.peak("1.234567")==1.234567)
    for(v in listOf("0","-1","NaN","Infinity","99",".1 dB","1e-4"))check(p.peak(v)==null)
    val tags=ReplayGainProbe.Tags(6.0,.8,-5.0,1.2)
    val track=p.calculate(tags,ReplayGainProbe.Mode.TRACK)
    val album=p.calculate(tags,ReplayGainProbe.Mode.ALBUM)
    check(track.limited&&abs(track.multiplier*.8-10.0.pow(-1.0/20))<1e-12)
    check(!album.limited&&abs(album.multiplier-10.0.pow(-5.0/20))<1e-12)
    check(p.calculate(tags,ReplayGainProbe.Mode.OFF).multiplier==1.0)
    check(p.calculate(tags.copy(trackGain=null),ReplayGainProbe.Mode.TRACK)==album)
    check(p.calculate(tags.copy(albumGain=null),ReplayGainProbe.Mode.ALBUM)==track)
    check(p.calculate(tags.copy(trackPeak=null),ReplayGainProbe.Mode.TRACK).multiplier<1.0)
    check(p.calculate(tags.copy(trackGain=Double.NaN,albumGain=null),ReplayGainProbe.Mode.TRACK).multiplier==1.0)
    val rng=kotlin.random.Random(20261205)
    repeat(100_000){
        val db=rng.nextDouble(-60.0,30.0);val peak=rng.nextDouble(.00001,16.0);val pre=rng.nextDouble(-12.0,12.0)
        val r=p.calculate(ReplayGainProbe.Tags(db,peak,null,null),ReplayGainProbe.Mode.TRACK,pre)
        check(r.multiplier.isFinite()&&r.multiplier>0.0)
        check(r.multiplier*peak<=10.0.pow(-1.0/20)+1e-12)
        check(r.multiplier<=10.0.pow((db+pre)/20)+1e-12)
    }
    println("PASS: metadata validation, track/album/off, missing-peak conservative fallback, 100000 clipping-bound cases")
    println("Example track multiplier=${track.multiplier}, album multiplier=${album.multiplier}")
}
