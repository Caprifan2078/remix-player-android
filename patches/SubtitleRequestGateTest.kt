package app.remix.player

fun main(){
    val gate=SubtitleRequestGate()
    val key=SubtitleRequestGate.Key("original","v1",180000)
    val other=key.copy(uri="remix")
    val edited=key.copy(revision="v2")
    val resized=key.copy(duration=150000)
    repeat(2000){
        val passive=gate.begin(key)
        check(gate.canRequest(key))
        check(!gate.request(other)&&!gate.request(edited)&&!gate.request(resized))
        check(!gate.finish(passive))
        val explicit=gate.begin(key)
        check(!gate.finish(passive))
        check(gate.request(key)&&gate.isRequested(key)&&!gate.canRequest(key))
        check(!gate.request(key))
        check(!gate.finish(passive))
        check(gate.finish(explicit)&&!gate.finish(explicit))
        check(!gate.isRequested(key))
    }
    println("PASS: 2000 passive-to-explicit requests, stale song/revision/duration, exactly-once completion")
}
