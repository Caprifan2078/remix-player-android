package app.remix.player

fun main(){
    val q=LyricsMatch.Query("Neon","Artist")
    val row=LyricsMatch.Candidate("Neon","Artist",180,true)
    val lrc="[00:01.00]Hello\n[00:03.00]World"
    fun pick(items:List<LyricsMatch.Candidate>,texts:List<String?>,query:LyricsMatch.Query=q)=LyricsMatch.chooseEquivalentTimed(query,180,items,texts)
    check(LyricsMatch.choose(q,180,listOf(row,row))==null)
    check(pick(listOf(row,row),listOf(lrc,lrc))==0)
    check(pick(listOf(row,row),listOf(lrc,lrc.replace("03.00","04.00")))==null)
    check(pick(listOf(row,row),listOf(lrc,null))==null)
    check(pick(listOf(row,row),listOf(lrc,lrc),LyricsMatch.Query("Neon (Jumpstyle)","Artist"))==null)
    check(pick(listOf(row,row),listOf(lrc,lrc),LyricsMatch.Query("Neon",""))==null)
    check(pick(listOf(row.copy(seconds=200),row.copy(seconds=200)),listOf(lrc,lrc))==null)
    check(pick(listOf(row),listOf(lrc))==0)
    check(pick(listOf(row,row),listOf(lrc))==null)
    val crowded=List(17){row}
    val conflicting=List(17){i->"[00:01.${(i%8).toString().padStart(2,'0')}]synthetic"}
    check(pick(crowded,conflicting)==null)
    check(pick(crowded,List(17){lrc})==0)
    val t=LibraryLyricsPlan.Track("id","Neon","Artist","id",null,"","")
    val c=LibraryLyricsPlan.Candidate("Neon","Artist",180,lrc,null)
    check(LibraryLyricsPlan.propose(t,180000,listOf(c,c),false).status==LibraryLyricsPlan.Status.TIMED)
    val different=c.copy(timed=lrc.replace("03.00","04.00"))
    check(LibraryLyricsPlan.propose(t,180000,listOf(c,different),false).status!=LibraryLyricsPlan.Status.TIMED)
    check(LibraryLyricsPlan.propose(t.copy(id="remix",group="id"),180000,listOf(c,c),false).status!=LibraryLyricsPlan.Status.TIMED)
    println("PASS identical catalogue timestamps resolved; conflicts, remix, missing artist and mismatches stay untrusted")
}
