package app.remix.player
internal object WidgetPolicy {
    enum class Size { COMPACT, MIX, STUDIO }
    fun size(width:Int,height:Int)=when {
        width>=280&&height>=208->Size.STUDIO
        width>=230&&height>=160->Size.MIX
        else->Size.COMPACT
    }
    /** Provider-specific cap shared by legacy rendering and the style preview. */
    fun providerSize(width:Int,height:Int,mini:Boolean,speedOnly:Boolean):Size{
        val available=size(width,height)
        return if(mini)Size.COMPACT else if(speedOnly&&available==Size.STUDIO)Size.MIX else available
    }
    /** Representative preview at the same layout tier as the current launcher slot. */
    fun previewSize(width:Int,height:Int,mini:Boolean,speedOnly:Boolean=false):Pair<Int,Int>{
        val w=width.coerceIn(120,280)
        return when(providerSize(width,height,mini,speedOnly)){
            Size.COMPACT->w to 64
            Size.MIX->w to 160
            Size.STUDIO->w to 208
        }
    }
    val effects=mapOf("fast" to "Sped Up + Bass","night" to "Nightcore + Bass","slow" to "Slowed + Reverb","reset" to "Оригинал")
    val routes=setOf("edit","save","genres","lyrics","queue")
    fun allowed(expected:String?,current:String?,mixing:Boolean)=!mixing&&!expected.isNullOrBlank()&&expected==current
    /** Revalidate a track-bound UI action at click time, not only on refresh. */
    fun runIfAllowed(expected:String?,current:String?,mixing:Boolean,action:()->Unit):Boolean {
        if(!allowed(expected,current,mixing))return false
        action();return true
    }
    fun selection(command:String,active:String):String?=effects[command]
}
