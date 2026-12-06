package app.remix.player

import kotlin.math.abs
fun main(){
    handoffAndPcmBoundaries()
    exactBlendEndpoints()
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

private fun handoffAndPcmBoundaries(){
    val h=HeardIntro()
    h.note("a","b",4000,.8f,true);h.note("a","c",0,0f,false);check(h.take("a","b",0)==null)
    h.note("a","b",1000,.8f,true);check(h.take("a","b",Long.MAX_VALUE)==null)
    check(AudioPassPolicy.blend(.5f,-.5f,Float.NaN)==.5f)
    check(AudioPassPolicy.blend(Float.MAX_VALUE,-Float.MAX_VALUE,.5f)==0f)
    repeat(10000){i->
        val p=1000L+i
        h.note("a","b",p,.2f,true);h.note("a","b",p-100,0f,false);check(h.take("a","b",p-41)==p);check(h.take("a","b",0)==null)
        h.note("a","b",p,.2f,true);h.note("a","c",0,0f,false);check(h.take("a","b",0)==null)
        h.note("a","b",p,.2f,true);check(h.take("a","b",p-40)==null)
    }
    val rng=kotlin.random.Random(139)
    repeat(100000){
        val a=Float.fromBits(rng.nextInt());val b=Float.fromBits(rng.nextInt());val w=Float.fromBits(rng.nextInt())
        val x=if(a.isFinite())a else 0f;val y=if(b.isFinite())b else 0f
        val v=AudioPassPolicy.blend(a,b,w);check(v.isFinite())
        val k=if(w.isNaN())0f else w.coerceIn(0f,1f)
        val expect=(x.toDouble()+(y.toDouble()-x.toDouble())*k).toFloat()
        check(abs(v.toDouble()-expect.toDouble())<=maxOf(abs(x.toDouble()),abs(y.toDouble()))*2e-7+1e-40)
    }
    val pcm=kotlin.random.Random(140)
    repeat(100000){val a=pcm.nextFloat()*2-1;val b=pcm.nextFloat()*2-1;val w=pcm.nextFloat();check(AudioPassPolicy.blend(a,b,w).toBits()==(if(w==0f)a else a+(b-a)*w).toBits())}
    println("PASS: handoff ownership/overflow, 10000 handoff cycles, 100000 finite fuzz cases, 100000 bit-identical normal mixes")
}

private fun exactBlendEndpoints(){
    check(AudioPassPolicy.blend(1f,1e-8f,1f).toBits()==1e-8f.toBits())
    val rng=kotlin.random.Random(159)
    repeat(100000){
        val a=Float.fromBits(rng.nextInt());val b=Float.fromBits(rng.nextInt())
        val x=if(a.isFinite())a else 0f;val y=if(b.isFinite())b else 0f
        for(w in listOf(0f,-1f,Float.NaN,Float.NEGATIVE_INFINITY))check(AudioPassPolicy.blend(a,b,w).toBits()==x.toBits())
        for(w in listOf(1f,2f,Float.POSITIVE_INFINITY))check(AudioPassPolicy.blend(a,b,w).toBits()==y.toBits())
        val w=rng.nextFloat().coerceIn(.00001f,.99999f)
        val old=x+(y-x)*w
        val expected=if(old.isFinite())old else (x.toDouble()+(y.toDouble()-x.toDouble())*w).toFloat()
        check(AudioPassPolicy.blend(a,b,w).toBits()==expected.toBits())
    }
    println("PASS: 700000 endpoint assertions, 100000 identical interior mixes")
}
