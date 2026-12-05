package app.remix.player

fun main(){
    val gate=MiniArtworkGate()
    check(!gate.select(null)&&!gate.start("A"))
    check(gate.select("A")&&gate.start("A"))
    repeat(10000){i->val key="track-$i";check(gate.select(key));check(!gate.start(key))}
    check(!gate.finish("wrong")&&!gate.resolve("A"))
    check(gate.finish("A"))
    check(gate.start("track-9999")&&!gate.start("track-9999"))
    check(gate.finish("track-9999")&&gate.resolve("track-9999"))
    check(!gate.start("track-9999")&&!gate.select("track-9999"))
    check(gate.select("A")&&gate.start("A"))
    check(gate.select("B")&&!gate.start("B"))
    check(gate.select("A")&&!gate.start("A"))
    check(gate.finish("A")&&gate.resolve("A"))
    check(!gate.start("A"))
    check(gate.select("B")&&gate.start("B"))
    check(gate.select(null)&&gate.finish("B")&&!gate.resolve("B"))
    check(gate.select("C")&&gate.start("C"))
    // A rejected submission releases the slot, so a later foreground tick may retry.
    check(gate.finish("C")&&gate.start("C")&&gate.finish("C"))
    check(gate.resolve("C"))
    println("PASS: 10000 rapid selections, single in-flight request, stale completion, A-B-A, empty selection, retry and resolved state")
}
