package app.remix.player
fun main(){
    check(AppPalette.all.size==5)
    check(AppPalette.all.map{it.id}.distinct().size==5)
    check(AppPalette.find(null)==AppPalette.default&&AppPalette.find("removed")==AppPalette.default)
    for(p in AppPalette.all){
        check(AppPalette.find(p.id)===p)
        for(bg in listOf(p.bg,p.surface))for(fg in listOf(-1,p.accent,p.muted,p.future,p.inactive)){
            check(AppPalette.contrast(fg,bg)>=4.5){p.id+": insufficient text contrast"}
        }
        check(AppPalette.contrast(p.bg,p.accent)>=4.5)
        check((p.selection ushr 24)==0x22)
    }
    check(AppPalette.find("amoled").bg==0xff000000.toInt())
    println("PASS: five persistent dark palettes, 55 contrast checks and safe fallback")
}
