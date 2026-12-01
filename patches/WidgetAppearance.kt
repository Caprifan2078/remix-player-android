package app.remix.player

/** Stable, versioned per-widget preferences. Layout modes adapt to available space. */
internal object WidgetAppearance {
    data class Palette(val name:String,val base:String,val edge:String,val accent:String,val text:String,val muted:String)
    val palettes=listOf(
        Palette("Amethyst","#171421","#282036","#D0BDFF","#FAF7FF","#C4BDD3"),
        Palette("Obsidian","#101115","#22242A","#F1F1F3","#FFFFFF","#B9BAC3"),
        Palette("Ocean","#0C1C29","#17344A","#87D8FF","#F2FAFF","#B5D3E5"),
        Palette("Jade","#0F201C","#1B382F","#A1EAC7","#F3FFF8","#B6D7C6"),
        Palette("Amber","#241A12","#3B2A1D","#FFD29A","#FFF9EF","#DFCCB5"),
        Palette("Rose","#251620","#3C2331","#FFB9D2","#FFF5FA","#E1BFD1")
    )
    enum class Format(val label:String){
        AUTO("Адаптивный"), MINIMAL("Минимал"), COVER("Обложка"), TRANSPORT("Управление"),
        EFFECTS("Ремиксы"), BATTERY("Наушники"), STUDIO("Студия")
    }
    data class Config(val palette:Int=0,val format:Format=Format.AUTO,val artwork:Boolean=true,val battery:Boolean=true)
    fun parse(palette:Int,format:String?,artwork:Boolean,battery:Boolean)=Config(
        palette.takeIf{it in palettes.indices}?:0,Format.values().firstOrNull{it.name==format}?:Format.AUTO,artwork,battery)
    /** Skip the embedded-picture decode for formats that never display artwork. */
    fun needsArtwork(config:Config,mini:Boolean):Boolean=!mini&&config.artwork&&config.format in setOf(Format.AUTO,Format.COVER,Format.STUDIO)
    /** Position text is local media time, not an extrapolated wall clock. */
    fun timeLabel(position:Long,duration:Long):String{
        fun fmt(ms:Long):String{
            val sec=ms.coerceAtLeast(0L)/1000L
            val h=sec/3600L;val m=sec/60L%60L;val s=sec%60L
            return if(h>0)"$h:"+m.toString().padStart(2,'0')+":"+s.toString().padStart(2,'0') else "$m:"+s.toString().padStart(2,'0')
        }
        if(duration<=0L)return "—"
        return fmt(position.coerceIn(0L,duration))+" / "+fmt(duration)
    }
    data class Rows(val art:Boolean,val artist:Boolean,val seek:Boolean,val effects:Boolean,val battery:Boolean,val studio:Boolean)
    fun rows(config:Config,expanded:Boolean,studio:Boolean):Rows{
        val mode=config.format
        val auto=mode==Format.AUTO
        val full=mode==Format.STUDIO
        return Rows(expanded&&config.artwork&&(auto||mode==Format.COVER||full),
            expanded,expanded&&mode!=Format.MINIMAL,
            expanded&&(auto||mode==Format.EFFECTS||full),
            expanded&&config.battery&&(auto||mode==Format.BATTERY||mode==Format.COVER||full),
            expanded&&studio&&(auto||full))
    }
}
