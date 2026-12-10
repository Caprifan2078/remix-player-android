package app.remix.player

fun main(){
    val lines=listOf("river bank", "water flows")
    val requests=mutableListOf<String>()
    val result=ContextualLyricLines.translate(lines,{s->
        requests.add(s)
        when {
            s.contains('⟦')->"⟦RP0⟧берег реки ⟦RP1⟧вода течёт⟦RP2⟧"
            s.contains('\n')->"берег реки вода течёт"
            else->error("must not translate separately")
        }
    },contextualMarkers=true)
    check(result==listOf("берег реки","вода течёт")&&requests.size==2)
    val damaged=ContextualLyricLines.translate(lines,{s->when{
        s.contains('⟦')->"⟦RP1⟧bad⟦RP0⟧wrong⟦RP2⟧"
        s.contains('\n')->"collapsed"
        else->"single $s"
    }},contextualMarkers=true)
    check(damaged==listOf("single river bank","single water flows"))
    val malformed=ContextualLyricLines.translate(lines,{s->when{
        s.contains('⟦')->"⟦RP0⟧a ⟦RPbad⟧ ⟦RP1⟧b⟦RP2⟧"
        s.contains('\n')->"collapsed"
        else->"single $s"
    }},contextualMarkers=true)
    check(malformed==listOf("single river bank","single water flows"))
    val errorFallback=ContextualLyricLines.translate(lines,{s->when{
        s.contains('⟦')->throw IllegalStateException("unavailable")
        s.contains('\n')->"collapsed"
        else->"single $s"
    }},contextualMarkers=true)
    check(errorFallback==listOf("single river bank","single water flows"))
    try {
        check(runCatching{ContextualLyricLines.translate(lines,{s->
            if(s.contains('⟦')){Thread.currentThread().interrupt();throw InterruptedException()}
            "collapsed"
        },contextualMarkers=true)}.exceptionOrNull() is InterruptedException)
    } finally {Thread.interrupted()}
    val sourceMarkers=listOf("⟦RP0⟧ hi","there");var marked=0
    ContextualLyricLines.translate(sourceMarkers,{s->if(s.contains("⟦RP1⟧"))marked++;if(s.contains('\n'))"collapsed" else s},contextualMarkers=true)
    check(marked==0)
    var count=0
    val repeated=List(12){if(it%2==0)"river bank" else "water flows"}
    ContextualLyricLines.translate(repeated,{s->count++;if(s.contains('⟦'))s else if(s.contains('\n'))"collapsed" else s},contextualMarkers=true)
    check(count==2)
    println("PASS context marker recovery, damaged/reordered boundaries, source marker guard and memo reuse")
}
