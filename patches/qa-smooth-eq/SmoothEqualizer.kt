package app.remix.player

/** Audio-thread owned EQ transition. Keep at most two filter banks and one scratch frame. */
internal class SmoothEqualizer(private val rate:Int,channels:Int){
    private val total=AudioPassPolicy.fadeFrames(rate).coerceAtLeast(2)
    private val scratch=FloatArray(channels)
    private var levels:List<Float>?=null
    private var current:GraphicEq?=null
    private var previous:GraphicEq?=null
    private var remaining=0
    val active:Boolean get()=current!=null||remaining>0

    /** Settings are immutable snapshots. Coalesce edits while a transition is active. */
    fun select(next:List<Float>){
        if(levels==next||remaining>0)return
        val filter=if(next.any{it!=0f})GraphicEq(rate,scratch.size,next)else null
        if(levels!=null&&(current!=null||filter!=null)){
            previous=current;remaining=total
        }
        current=filter;levels=next
    }
    fun frame(samples:FloatArray){
        if(remaining==0){current?.frame(samples);return}
        samples.copyInto(scratch)
        previous?.frame(scratch)
        current?.frame(samples)
        val weight=(total-remaining).toFloat()/(total-1)
        for(i in samples.indices)samples[i]=AudioPassPolicy.blend(scratch[i],samples[i],weight)
        remaining--
        if(remaining==0)previous=null
    }
}
