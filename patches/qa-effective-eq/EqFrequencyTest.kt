package app.remix.player

import kotlin.math.*
import kotlin.random.Random

fun main(){
    val random=Random(20261205)
    var cases=0;var frames=0L
    for(rate in listOf(8000,11025,16000,22050,24000,32000,44100,48000,96000))for(channels in listOf(1,2,6,8)){
        val valid=EqualizerSettings.frequencies.map{it<rate*.45}
        repeat(24){case->
            val levels=List(10){i->if(!valid[i])0f else if(case==0&&i==0)-6f else if(case==0)0f else random.nextInt(-12,13).toFloat()}
            val other=levels.mapIndexed{i,v->if(valid[i])v else if(case==0)12f else random.nextInt(-12,13).toFloat()}
            val a=GraphicEq(rate,channels,levels);val b=GraphicEq(rate,channels,other)
            val left=FloatArray(channels);val right=FloatArray(channels)
            repeat(1024){n->
                for(c in 0 until channels){left[c]=(.4*sin(2*PI*440*n/rate+c*.3)+.09*sin(2*PI*31*n/rate)).toFloat()}
                left.copyInto(right);a.frame(left);b.frame(right)
                check(left.contentEquals(right)){"Unsupported EQ band changes audible output: rate=$rate channels=$channels case=$case frame=$n before=${left[0]} after=${right[0]}"}
                check(left.all{it.isFinite()&&abs(it)<=1f});frames++
            };cases++
        }
    }
    // All supported-band settings still have an effect; ignored bands alone remain bit-identical.
    val eq=GraphicEq(8000,2,List(10){if(it>=7)12f else 0f})
    val samples=floatArrayOf(-1f,.9999695f);val orig=samples.copyOf();eq.frame(samples);check(samples.contentEquals(orig))
    val flat=GraphicEq(48000,1,List(10){0f});val boosted=GraphicEq(48000,1,List(10){if(it==5)6f else 0f});var diff=0.0
    repeat(4800){n->val x=sin(2*PI*1000*n/48000).toFloat()*.2f;val a=floatArrayOf(x);val b=floatArrayOf(x);flat.frame(a);boosted.frame(b);diff+=abs(a[0]-b[0])};check(diff>0.01)
    println("PASS: $cases settings/rate/channel cases; $frames identical frames, inactive-band dry identity and supported-band positive control")
}
