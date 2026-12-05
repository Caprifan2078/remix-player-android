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
    val good="[00:02.000]<00:02.000>One <00:03.000>two three four five\n[00:10.000]Six seven eight nine ten"
    fun status(raw:String,track:LibraryLyricsPlan.Track=base)=core.propose(track,120000,listOf(row.copy(timed=raw)),false).status
    check(status(good)==LibraryLyricsPlan.Status.TIMED)
    val bad=listOf(good.replace("00:03.000","00:01.000"),good.replace("00:03.000","00:60.000"),good.replace("00:03.000","00:12.000"),good.replace("00:03.000","00:02.000"),good.replace("00:03.000","00:10.000"),good.replace("<00:03.000>","<00:02.500><00:03.000>"))
    for(s in bad){check(status(s)==LibraryLyricsPlan.Status.WORDS);check(status(s,base.copy(own=plain,effective=plain))==LibraryLyricsPlan.Status.REVIEW)}
    var markers=0
    for(i in 0..1000){val ms=1500+i*10;val stamp="00:%02d.%03d".format(java.util.Locale.ROOT,ms/1000,ms%1000);val actual=status(good.replace("00:03.000",stamp));check(actual==(if(ms in 2001..9999)LibraryLyricsPlan.Status.TIMED else LibraryLyricsPlan.Status.WORDS));markers++}
    println("PASS: $markers boundary cases and six malformed marker cases, existing text retained")
    val invalidLines=listOf(lrc.replace("[00:02.000]","[00:60.000][00:02.000]"),lrc.replace("00:10.000","00:02.000"),"[offset:-3000]\n$lrc","[offset:999999999999999999999]\n$lrc","[offset:abc]\n$lrc","[offset:0]\n[offset:100]\n$lrc",lrc.replace("One two","One [00:60.000]two"),lrc.replace("[00:10.000]","[03:00.000][00:10.000]"))
    for(raw in invalidLines){
        check(status(raw)==LibraryLyricsPlan.Status.WORDS){"Accepted invalid: $raw"}
        check(status(raw,base.copy(own=plain,effective=plain))==LibraryLyricsPlan.Status.REVIEW)
    }
    check(status("[offset:+1000]\n$lrc")==LibraryLyricsPlan.Status.TIMED)
    check(status("[offset:-2000]\n$lrc")==LibraryLyricsPlan.Status.TIMED)
    check(status("[ar:Artist]\n[ti:Example]\n$lrc")==LibraryLyricsPlan.Status.TIMED)
    check(status(lrc+"\n[00:30.000]")==LibraryLyricsPlan.Status.TIMED)
    var offsets=0
    for(offset in -2500..2500 step 5){
        val raw="[offset:$offset]\n$lrc"
        check(status(raw)==(if(offset>=-2000)LibraryLyricsPlan.Status.TIMED else LibraryLyricsPlan.Status.WORDS)){"offset=$offset"}
        offsets++
    }
    println("PASS: $offsets offset boundaries, eight malformed documents and valid controls")
    var count=0
    for(i in 0 until 351)for(delta in -4..4)for(complete in listOf(false,true))for(edit in listOf(false,true)){
        val t=base.copy(id="t$i",group="t$i",own=if(edit)plain else "",effective=if(edit)plain else "")
        val r=get(t,120000+delta*1000L,listOf(row),!complete)
        val expected=if(!complete)LibraryLyricsPlan.Status.NETWORK else if(kotlin.math.abs(delta)<=1)LibraryLyricsPlan.Status.TIMED else if(edit)LibraryLyricsPlan.Status.REVIEW else LibraryLyricsPlan.Status.WORDS
        check(r.status==expected){"$delta $complete $edit ${r.status} != $expected"};check(core.canApply(r,t)==(expected in setOf(LibraryLyricsPlan.Status.TIMED,LibraryLyricsPlan.Status.WORDS)));count++
    }
    println("PASS: $count 351-track catalogue cases; identity, duration, cancellation/incomplete, revisions, plain retention, malformed/ambiguous timing")
}
