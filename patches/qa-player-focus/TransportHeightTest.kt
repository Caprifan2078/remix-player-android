package app.remix.player
fun main(){
    val old=PlayerUiSafety.playerArtworkSide(288,570,370,100)
    check(old+372>=640*86/100)
    val fixed=PlayerUiSafety.artworkForTransport(288,570,370,100,640,372)
    check(fixed==152&&fixed+372==640*82/100)
    var count=0
    for(h in 320..1600 step 8)for(pref in listOf(100,160,240,320,440,800))for(extra in listOf(0,24,48,80))for(fixedCenter in 100..800 step 20){
        val viewport=h-extra
        val reserved=(fixedCenter+40).toLong()
        val min=100
        val base=PlayerUiSafety.playerArtworkSide(pref,viewport,reserved,min)
        val side=PlayerUiSafety.artworkForTransport(pref,viewport,reserved,min,h,fixedCenter.toLong())
        check(side in min..base)
        val room=h.toLong()*82/100-fixedCenter
        if(room>=min)check(side+fixedCenter<=h.toLong()*82/100)else check(side==min)
        if(viewport-reserved>=min)check(side+reserved<=viewport)
        check(PlayerUiSafety.artworkForTransport(pref,viewport,reserved,min,h,fixedCenter.toLong())==side)
        count++
    }
    check(PlayerUiSafety.artworkForTransport(300,0,400,100,640,200)==300)
    println("PASS: $count window/viewport/control-center cases; minimum artwork fallback; 82% target when feasible")
}
