package app.remix.player
fun main(){
    var count=0
    for(viewport in 180..1800 step 5)for(preferred in listOf(100,160,240,320,440,800))for(reserved in 0..900 step 15){
        val side=PlayerUiSafety.playerArtworkSide(preferred,viewport,reserved.toLong(),100)
        check(side in 100..preferred)
        check(side<=maxOf(100,viewport*2/5))
        if(viewport-reserved>=100)check(side+reserved<=viewport)
        else check(side==100)
        count++
    }
    check(PlayerUiSafety.playerArtworkSide(440,800,400,100)==320)
    check(PlayerUiSafety.playerArtworkSide(440,0,400,100)==440)
    check(PlayerUiSafety.playerArtworkSide(300,580,420,100)==160)
    println("PASS: $count viewport/artwork/reservation combinations; compact scroll fallback and tall-screen transport budget")
}
