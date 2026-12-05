package app.remix.player
fun main(){
    val core=LibraryLyricsPlan
    val base=LibraryLyricsPlan.Track("a","Example","Artist","a",null,"","")
    val plain="One two three four five\nSix seven eight nine ten"
    val lrc="[00:02.000]One two three four five\n[00:10.000]Six seven eight nine ten"
    val row=LibraryLyricsPlan.Candidate("Example","Artist",120,lrc,plain)
    fun get(t:LibraryLyricsPlan.Track=base,d:Long=120000,rows:List<LibraryLyricsPlan.Candidate> = listOf(row),partial:Boolean=false)=core.propose(t,d,rows,partial)
    check(get().status==LibraryLyricsPlan.Status.TIMED)
    check(get(t=base.copy(own=plain,effective=plain)).status==LibraryLyricsPlan.Status.TIMED)
    check(get(t=base.copy(own="Different words",effective="Different words")).status==LibraryLyricsPlan.Status.REVIEW)
    check(get(t=base.copy(own=lrc,effective=lrc)).status==LibraryLyricsPlan.Status.UNCHANGED)
    check(get(t=base.copy(title="Example (Nightcore)",group="root",ratio=1.2)).status==LibraryLyricsPlan.Status.WORDS)
    check(get(t=base.copy(artist="Unknown artist")).status==LibraryLyricsPlan.Status.REVIEW)
    check(get(rows=listOf(row.copy(artist="Other"))).status==LibraryLyricsPlan.Status.REVIEW)
    check(get(rows=listOf(row,row.copy(timed=lrc.replace("00:02","00:03")))).status==LibraryLyricsPlan.Status.WORDS)
    check(get(rows=listOf(row.copy(timed="[03:00.000]Wrong time"))).status==LibraryLyricsPlan.Status.WORDS)
    check(get(rows=listOf(row.copy(timed=lrc+"\nUnmeasured verse"))).status==LibraryLyricsPlan.Status.WORDS)
    check(get(partial=true).status==LibraryLyricsPlan.Status.NETWORK)
    check(get(d=0).status==LibraryLyricsPlan.Status.UNREADABLE)
    check(get(rows=emptyList()).status==LibraryLyricsPlan.Status.NOT_FOUND)
    check(core.canApply(get(),base));check(!core.canApply(get(),base.copy(title="Edited")));check(!core.canApply(get(),base.copy(own=plain,effective=plain)))
    var count=0
    for(i in 0 until 351)for(delta in -4..4)for(complete in listOf(false,true))for(edit in listOf(false,true)){
        val t=base.copy(id="t$i",group="t$i",own=if(edit)plain else "",effective=if(edit)plain else "")
        val r=get(t,120000+delta*1000L,listOf(row),!complete)
        val expected=if(!complete)LibraryLyricsPlan.Status.NETWORK else if(kotlin.math.abs(delta)<=1)LibraryLyricsPlan.Status.TIMED else if(edit)LibraryLyricsPlan.Status.REVIEW else LibraryLyricsPlan.Status.WORDS
        check(r.status==expected){"$delta $complete $edit ${r.status} != $expected"};check(core.canApply(r,t)==(expected in setOf(LibraryLyricsPlan.Status.TIMED,LibraryLyricsPlan.Status.WORDS)));count++
    }
    println("PASS: $count 351-track catalogue cases; identity, duration, cancellation/incomplete, revisions, plain retention, malformed/ambiguous timing")
}
