package app.remix.player

private data class TestRow(val candidate:LyricsMatch.Candidate,val raw:String)
fun main(){
    val q=LyricsMatch.Query("Synthetic","Artist")
    val row=LyricsMatch.Candidate("Synthetic","Artist",320,true)
    val seed=TestRow(row,"[00:01.00]first")
    fun select(rows:List<TestRow>)=LyricsMatch.chooseEquivalentTimed(q,320,rows.map{it.candidate},rows.map{it.raw})
    val conflicting=List(17){i->TestRow(row,"[00:01.${(i%8).toString().padStart(2,'0')}]synthetic")}
    var calls=0
    val result=LyricRequestPlan.collect(listOf("search"),LyricRequestPlan.Budget(),listOf(seed),load={_,_->calls++;conflicting}){select(it)!=null}
    check(calls==1&&!result.incomplete&&select(result.rows)==null)
    calls=0
    val matching=LyricRequestPlan.collect(listOf("search"),LyricRequestPlan.Budget(),listOf(seed),load={_,_->calls++;listOf(seed,seed)}){select(it)!=null}
    check(calls==1&&!matching.incomplete&&select(matching.rows)!=null)
    println("PASS cached candidate is checked against catalogue conflicts before automatic timing")
}
