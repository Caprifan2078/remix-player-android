package app.remix.player
fun main(){
    var count=0
    for(w in -20..600 step 5)for(h in -20..400 step 5)for(mini in listOf(false,true))for(speed in listOf(false,true)){
        val actual=WidgetPolicy.size(w,h)
        val expected=if(mini)WidgetPolicy.Size.COMPACT else if(speed&&actual==WidgetPolicy.Size.STUDIO)WidgetPolicy.Size.MIX else actual
        check(WidgetPolicy.providerSize(w,h,mini,speed)==expected)
        val (pw,ph)=WidgetPolicy.previewSize(w,h,mini,speed)
        check(pw in 120..280);check((pw>=180)==(w>=180));check(WidgetPolicy.size(pw,ph)==expected);count++
    }
    check(WidgetPolicy.previewSize(360,240,false,true)==(280 to 160))
    check(WidgetPolicy.previewSize(360,240,false,false)==(280 to 208))
    check(WidgetPolicy.previewSize(360,240,true,true)==(280 to 64))
    println("PASS: $count size/provider combinations plus three boundaries")
}
