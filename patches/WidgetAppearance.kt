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
    data class Rows(val art:Boolean,val artist:Boolean,val seek:Boolean,val effects:Boolean,val battery:Boolean,val studio:Boolean)
    fun rows(config:Config,expanded:Boolean,studio:Boolean):Rows{
        val mode=config.format
        return Rows(expanded&&config.artwork&&mode in setOf(Format.AUTO,Format.COVER,Format.STUDIO),
            expanded,expanded&&mode!=Format.MINIMAL,
            expanded&&mode in setOf(Format.AUTO,Format.EFFECTS,Format.STUDIO),
            expanded&&config.battery&&mode in setOf(Format.AUTO,Format.BATTERY,Format.COVER,Format.STUDIO),
            studio&&mode in setOf(Format.AUTO,Format.STUDIO))
    }
}
