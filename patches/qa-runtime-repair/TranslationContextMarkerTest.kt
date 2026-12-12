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
    val verses=listOf("one","two","three","four")
    val calls=mutableListOf<String>()
    val paired=ContextualLyricLines.translate(verses,{s->
        calls.add(s)
        when {
            s.contains('⟦')->"collapsed markers"
            s.count{it=='\n'}==3->"collapsed block"
            s.count{it=='\n'}==1->s.lines().joinToString("\n"){"translated $it"}
            else->error("pair context should preserve lines")
        }
    },contextualMarkers=true)
    check(paired==verses.map{"translated $it"}&&calls.size==4){"$paired $calls"}
    val failedPair=ContextualLyricLines.translate(verses,{s->when{
        s.contains('⟦')->"collapsed markers"
        s.count{it=='\n'}==3->"collapsed block"
        s.count{it=='\n'}==1->throw IllegalStateException("pair unavailable")
        else->"translated $s"
    }},contextualMarkers=true)
    check(failedPair==verses.map{"translated $it"})
    try{
        val err=runCatching{ContextualLyricLines.translate(verses,{s->when{
            s.contains('⟦')->"collapsed markers"
            s.count{it=='\n'}==3->"collapsed block"
            s.count{it=='\n'}==1->throw InterruptedException("cancel")
            else->"translated $s"
        }},contextualMarkers=true)}.exceptionOrNull()
        check(err is InterruptedException)
    }finally{Thread.interrupted()}
    var pairProbes=0
    val many=List(12){"line $it"}
    val singles=ContextualLyricLines.translate(many,{s->
        if(!s.contains('⟦')&&s.count{it=='\n'}==1)pairProbes++
        if(s.contains('\n')||s.contains('⟦')) "collapsed" else "translated $s"
    },contextualMarkers=true)
    check(singles==many.map{"translated $it"}&&pairProbes==1){"pair probes=$pairProbes"}
    println("PASS context marker recovery, damaged/reordered boundaries, source marker guard and memo reuse")
}
