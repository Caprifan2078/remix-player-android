package app.remix.player
fun main(){
    val preferred=249;val viewport=440;val reserved=247L
    check(preferred+reserved>viewport)
    check(PlayerUiSafety.artworkSide(preferred,viewport,reserved,100)==193)
    check(PlayerUiSafety.artworkSide(340,800,230,100)==340)
    check(PlayerUiSafety.artworkSide(340,180,230,100)==100)
    check(PlayerUiSafety.artworkSide(340,0,230,100)==340)
    val random=java.util.Random(160)
    repeat(50000){
        val min=1+random.nextInt(200);val ideal=min+random.nextInt(900)
        val height=1+random.nextInt(3000);val fixed=random.nextInt(3000).toLong()
        val actual=PlayerUiSafety.artworkSide(ideal,height,fixed,min)
        check(actual in min..ideal)
        if(height-fixed>=min)check(actual+fixed<=height)
        if(height-fixed>=ideal)check(actual==ideal)
        if(height-fixed<min)check(actual==min)
    }
    println("PASS: compact/large/short viewport, 50000 adaptive artwork sizing scenarios")
}
