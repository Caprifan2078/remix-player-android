package app.remix.player

/** Per-dialog touch state. A timer must not overwrite a pending user seek. */
internal class OnlinePreviewSeek {
    private var dragging=false
    fun begin(){dragging=true}
    private fun target(progress:Int,duration:Long):Long?{
        if(duration<=0)return null
        val p=progress.coerceIn(0,1000)
        return (duration/1000)*p+(duration%1000)*p/1000
    }
    fun change(progress:Int,duration:Long,fromUser:Boolean):Long?=
        if(fromUser&&!dragging)target(progress,duration)else null
    fun end(progress:Int,duration:Long):Long?{
        if(!dragging)return null
        dragging=false
        return target(progress,duration)
    }
    fun display(position:Long,duration:Long):Int?{
        if(dragging||duration<=0)return null
        val p=position.coerceIn(0,duration)
        return if(p<=Long.MAX_VALUE/1000)(p*1000/duration).toInt()
            else (p.toDouble()/duration*1000).toInt().coerceIn(0,1000)
    }
}
