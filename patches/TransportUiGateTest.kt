package app.remix.player
fun main(){
    val gate=TransportUiGate()
    var updates=0
    repeat(10000){if(gate.changed(false,false,0,1,2,3))updates++}
    check(updates==1)
    check(gate.changed(true,false,0,1,2,3))
    check(!gate.changed(true,false,0,1,2,3))
    check(gate.changed(true,true,0,1,2,3))
    check(gate.changed(true,true,1,1,2,3))
    check(gate.changed(true,true,2,1,2,3))
    check(!gate.changed(true,true,2,1,2,3))
    check(gate.changed(true,true,2,4,2,3))
    check(gate.changed(true,true,2,4,5,3))
    check(gate.changed(true,true,2,4,5,6))
    gate.reset()
    check(gate.changed(true,true,2,4,5,6))
    check(!gate.changed(true,true,2,4,5,6))
    val rng=kotlin.random.Random(59)
    var last:List<Int>?=null
    gate.reset()
    repeat(10000){
        val row=if(it%3==0&&last!=null)last!! else List(6){rng.nextInt(2)}
        val expected=row!=last
        check(gate.changed(row[0]!=0,row[1]!=0,row[2],row[3],row[4],row[5])==expected)
        last=row
    }
    println("PASS: 10000 unchanged frames => 1 icon pass; 10000 mixed-state frames; playback, shuffle, repeat, palette, reset")
}
