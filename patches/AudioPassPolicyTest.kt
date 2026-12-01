package app.remix.player

import kotlin.math.abs
fun main(){
    check(!AudioPassPolicy.needsEffects(0f,0f,-0f,0f,0f))
    for(i in 0..4){
        val a=FloatArray(5);a[i]=.01f
        check(AudioPassPolicy.needsEffects(a[0],a[1],a[2],a[3],a[4]))
    }
    check(AudioPassPolicy.directOffline(1f,1f))
    check(!AudioPassPolicy.directOffline(1.25f,1f))
    check(!AudioPassPolicy.directOffline(1f,1.25f))
    check(!AudioPassPolicy.directOffline(Float.NaN,1f))
    val rng=kotlin.random.Random(74)
    var reduced=0
    repeat(100_000){
        val peak=rng.nextFloat()*4f
        val g=AudioPassPolicy.eqPeakGain(peak)
        check(g in 0f..1f)
        check(peak*g<=AudioPassPolicy.EQ_CEILING+1e-6f)
        if(peak<=AudioPassPolicy.EQ_CEILING)check(g==1f)else reduced++
        val right=peak*.37f
        check(abs(right*g-peak*g*.37f)<1e-6f)
    }
    check(reduced>0)
    check(AudioPassPolicy.eqPeakGain(Float.NaN)==0f)
    check(AudioPassPolicy.eqPeakGain(Float.POSITIVE_INFINITY)==0f)
    check(AudioPassPolicy.eqPeakGain(-1f)==0f)
    for(value in -32768..32767)check(AudioPassPolicy.pcm16(value/32768f).toInt()==value)
    for(value in listOf(Float.NaN,Float.POSITIVE_INFINITY,Float.NEGATIVE_INFINITY))check(AudioPassPolicy.pcm16(value).toInt()==0)
    check(AudioPassPolicy.pcm16(100f).toInt()==32767)
    check(AudioPassPolicy.pcm16(-100f).toInt()==-32768)
    for(rate in listOf(8000,22050,44100,48000,96000,192000,384000)){
        val n=AudioPassPolicy.fadeFrames(rate)
        check(n==rate/100)
        var previous=-1f
        for(i in n downTo 0){
            val w=AudioPassPolicy.fadeWeight(i,n)
            check(w in 0f..1f&&w>=previous)
            val mixed=AudioPassPolicy.blend(.8f,-.8f,w)
            check(mixed in -.800001f.. .800001f)
            if(i==n)check(mixed==.8f)
            if(i==0)check(abs(mixed+.8f)<1e-6f)
            if(previous>=0f)check(w-previous<=1f/n+1e-6f)
            previous=w
        }
    }
    check(AudioPassPolicy.blend(Float.NaN,Float.POSITIVE_INFINITY,.5f)==0f)
    println("PASS: effect bypass, exact offline identity and 100000 linked peak-margin cases")
}
