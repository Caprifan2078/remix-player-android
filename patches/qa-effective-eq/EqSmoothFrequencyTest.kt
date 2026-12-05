package app.remix.player
import kotlin.math.*

fun main(){
    var frames=0
    for(rate in listOf(8000,11025,16000,22050,24000,32000))for(channels in listOf(1,2,6,8)){
        val clean=List(10){if(it==1)6f else 0f}
        val ignored=EqualizerSettings.frequencies.mapIndexed{i,hz->if(hz>=rate*.45)12f else clean[i]}
        val a=SmoothEqualizer(rate,channels);val b=SmoothEqualizer(rate,channels)
        a.select(clean);b.select(clean)
        val x=FloatArray(channels);val y=FloatArray(channels)
        repeat(4096){n->
            // Every other 32 frames, ask to change only unavailable filters.
            if(n%32==0)b.select(if(n%64==0)ignored else clean)
            for(c in 0 until channels)x[c]=(.4*sin(2*PI*440*n/rate+c*.3)+.09*sin(2*PI*62*n/rate)).toFloat()
            x.copyInto(y);a.frame(x);b.frame(y)
            check(x.contentEquals(y)){"Unchanged effective EQ reset filter state: $rate Hz, $channels channels, frame $n, ${x[0]} vs ${y[0]}"};frames++
        }
        val dry=SmoothEqualizer(rate,channels);dry.select(EqualizerSettings.frequencies.map{if(it>=rate*.45)12f else 0f});check(!dry.active)
    }
    println("PASS: $frames frames; 3072 inactive-band updates preserve live filter state; ignored-only settings stay on dry path")
}
