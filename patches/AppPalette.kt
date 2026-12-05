package app.remix.player

/** Shared dark design tokens. All text contrasts are tested against both backgrounds. */
internal data class AppPalette(
    val id:String,val name:String,val detail:String,val bg:Int,val surface:Int,
    val accent:Int,val muted:Int,val future:Int,val inactive:Int
){
    val selection:Int get()=(accent and 0x00ffffff) or 0x22000000
    companion object{
        val all=listOf(
            AppPalette("graphite","Графит","Холодный графит и мягкий лавандовый акцент",0xff0c0e14.toInt(),0xff1d212d.toInt(),0xffc0b0ff.toInt(),0xffaeb5c8.toInt(),0xff9a99aa.toInt(),0xffa1a1b0.toInt()),
            AppPalette("amoled","AMOLED","Чистый чёрный и тёплый белый акцент",0xff000000.toInt(),0xff161616.toInt(),0xffe6d9c6.toInt(),0xffbababa.toInt(),0xffa0a0a0.toInt(),0xffa0a0a0.toInt()),
            AppPalette("ocean","Океан","Глубокий синий и ледяной голубой",0xff0a131e.toInt(),0xff1b2b3d.toInt(),0xff9fd5ff.toInt(),0xffb7c8db.toInt(),0xffa6bbd1.toInt(),0xffa2b8cf.toInt()),
            AppPalette("bronze","Бронза","Тёплый уголь и приглушённое золото",0xff17120f.toInt(),0xff2e2420.toInt(),0xffefc491.toInt(),0xffd0bfb2.toInt(),0xffb8a99d.toInt(),0xffb8a99d.toInt()),
            AppPalette("forest","Лес","Хвойный фон и светлый шалфей",0xff0e1714.toInt(),0xff20332b.toInt(),0xffb1deb9.toInt(),0xffbaccc1.toInt(),0xffa7beb0.toInt(),0xffa7beb0.toInt())
        )
        val default get()=all.first()
        fun find(id:String?)=all.firstOrNull{it.id==id}?:default
        fun contrast(a:Int,b:Int):Double{
            fun luminance(c:Int):Double{
                fun channel(shift:Int):Double{
                    val v=((c ushr shift) and 255)/255.0
                    return if(v<=0.04045)v/12.92 else Math.pow((v+0.055)/1.055,2.4)
                }
                return .2126*channel(16)+.7152*channel(8)+.0722*channel(0)
            }
            val x=luminance(a);val y=luminance(b)
            return (maxOf(x,y)+.05)/(minOf(x,y)+.05)
        }
    }
}
