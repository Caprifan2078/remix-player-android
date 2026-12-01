package app.remix.player
fun main(){
    val p=WidgetAppearance
    check(p.parse(-1,"bad",true,true)==WidgetAppearance.Config())
    check(p.parse(999,null,true,true)==WidgetAppearance.Config())
    check(p.palettes.size==6&&p.palettes.map{it.name}.distinct().size==6)
    fun luminance(hex:String):Double{
        val n=hex.removePrefix("#").toInt(16)
        fun linear(v:Int):Double {val s=v/255.0;return if(s<=.04045)s/12.92 else Math.pow((s+.055)/1.055,2.4)}
        return .2126*linear(n shr 16 and 255)+.7152*linear(n shr 8 and 255)+.0722*linear(n and 255)
    }
    fun contrast(a:String,b:String):Double{val x=luminance(a);val y=luminance(b);return (maxOf(x,y)+.05)/(minOf(x,y)+.05)}
    for(c in p.palettes){
        check(contrast(c.text,c.base)>=4.5&&contrast(c.text,c.edge)>=4.5)
        check(contrast(c.muted,c.base)>=4.5&&contrast(c.muted,c.edge)>=4.5)
        check(contrast(c.accent,c.edge)>=4.5)
        check(contrast(c.base,c.accent)>=4.5) // selected chip foreground
    }
    for(f in WidgetAppearance.Format.values())for(art in listOf(true,false))for(bat in listOf(true,false)){
        val cfg=WidgetAppearance.Config(0,f,art,bat)
        val small=p.rows(cfg,false,false)
        check(!small.art&&!small.seek&&!small.effects&&!small.battery&&!small.studio)
        val full=p.rows(cfg,true,true)
        check(art||!full.art);check(bat||!full.battery)
        check(!p.rows(cfg,true,false).studio)
        check(!p.rows(cfg,false,true).studio)
        for(expanded in listOf(false,true))for(studio in listOf(false,true)){
            val rows=p.rows(cfg,expanded,studio)
            if(!expanded)check(!rows.art&&!rows.artist&&!rows.seek&&!rows.effects&&!rows.battery&&!rows.studio)
        }
    }
    check(p.rows(WidgetAppearance.Config(format=WidgetAppearance.Format.MINIMAL),true,true).let{!it.seek&&!it.battery&&!it.effects})
    check(p.rows(WidgetAppearance.Config(format=WidgetAppearance.Format.EFFECTS),true,true).effects)
    check(p.rows(WidgetAppearance.Config(format=WidgetAppearance.Format.BATTERY),true,true).let{it.battery&&!it.effects})
    for(f in WidgetAppearance.Format.values())for(art in listOf(true,false))for(mini in listOf(true,false)){
        val cfg=WidgetAppearance.Config(format=f,artwork=art)
        check(p.needsArtwork(cfg,mini)==(!mini&&p.rows(cfg,true,true).art))
    }
    check(p.timeLabel(0,160000)=="0:00 / 2:40")
    check(p.timeLabel(61999,160000)=="1:01 / 2:40")
    check(p.timeLabel(-50,1000)=="0:00 / 0:01")
    check(p.timeLabel(9999,1000)=="0:01 / 0:01")
    check(p.timeLabel(3600000,3661000)=="1:00:00 / 1:01:01")
    check(p.timeLabel(100,0)=="—")
    println("PASS: all 28 artwork policy combinations and six clamped time-label cases")
    println("PASS: six contrast-checked palettes, seven adaptive formats, invalid prefs and visibility rules")
}
