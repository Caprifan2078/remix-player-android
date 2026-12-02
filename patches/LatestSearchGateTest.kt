package app.remix.player

fun main(){
    val gate=LatestSearchGate()
    repeat(10000){i->
        val first=gate.begin(Any(),"query $i")
        val second=gate.begin(first.owner,"query ${i+1}")
        check(!gate.finish(first));check(gate.finish(second));check(!gate.finish(second))
        val old=gate.begin(first.owner,"same")
        gate.invalidate()
        val recreated=gate.begin(Any(),"same")
        check(!gate.finish(old));check(gate.finish(recreated))
        val detached=gate.begin(recreated.owner,"same")
        gate.invalidate();check(!gate.finish(detached))
    }
    println("PASS: 10000 latest-result ownership cycles, detached pane, repeated query and stale completion")
}
