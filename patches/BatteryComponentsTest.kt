package app.remix.player
fun main(){
    val b=BatteryComponents
    fun s(id:Int?,p:Int?)=BatteryComponents.Sample(id,p)
    val d=byteArrayOf(4,0,0xad.toByte(),0x27,1,0x0d,1)
    check(b.description(d)==b.LEFT)
    for(i in 0..4)for(v in 0..255){
        if(v==(d[i].toInt() and 255))continue
        check(b.description(d.copyOf().apply{this[i]=v.toByte()})==null)
    }
    for(id in 0..65535){
        val descriptor=d.copyOf().apply{this[5]=id.toByte();this[6]=(id ushr 8).toByte()}
        check(b.description(descriptor)==id)
    }
    check(b.description(d.copyOf(6))==null)
    check(b.description(d.copyOf().apply{this[4]=2})==null)
    val full=b.combine(listOf(s(b.RIGHT,82),s(b.MAIN,43),s(b.LEFT,91)))
    check(full.split&&full.left==91&&full.right==82&&full.case==43&&full.single==null)
    check(full.compact()=="Л 91% · П 82% · К 43%")
    check(b.combine(listOf(s(b.MAIN,70))).single==70)
    check(b.combine(listOf(s(null,50))).single==50)
    check(b.combine(listOf(s(null,40),s(null,50))).known()==false)
    check(b.combine(listOf(s(b.LEFT,50),s(b.MAIN,70))).case==null)
    check(b.combine(listOf(s(b.LEFT,70),s(b.LEFT,80),s(b.RIGHT,90))).left==null)
    check(b.combine(listOf(s(b.LEFT,101),s(b.RIGHT,0))).right==0)
    check(b.combine(listOf(s(b.LEFT,93),s(b.LEFT,93),s(b.RIGHT,93))).compact()=="Л 93% · П 93% · К —%")
    check(b.combine(listOf(s(b.LEFT,null),s(b.LEFT,93),s(b.RIGHT,93))).left==93)
    check(b.combine(listOf(s(b.LEFT,93))).right==null)
    check(b.combine(listOf(s(b.LEFT,93),s(b.LEFT,94),s(b.RIGHT,93))).left==null)
    check(b.combine(emptyList()).compact()=="—%")
    check(b.combine(listOf(s(b.RIGHT,93))).compact()=="Л —% · П 93% · К —%")
    check(b.combine(listOf(s(b.LEFT,93),s(b.RIGHT,93))).compact()=="Л 93% · П 93% · К —%")
    check(b.retain("device-a",120000,"device-a",90000))
    check(!b.retain("device-a",120000,"device-a",120000))
    check(!b.retain("device-a",120000,"device-b",90000))
    check(!b.retain(null,120000,"device-a",90000))
    repeat(1000){n->check(b.combine(listOf(s(b.LEFT,91),s(b.MAIN,43),s(b.RIGHT,82)).shuffled(kotlin.random.Random(n)))==full)}
    println("PASS: named battery components, missing/duplicate values, single battery and 1000 reordered readings")
}
