package app.remix.player

fun main(){
    val legacy="[ar:Artist]\n[00:02.000]First second\n[00:06.000]Third line"
    fun doc(start:Long=2000,word:Long=2500,indentless:Boolean=false):String{
        val raw="""version: '1.0'
metadata:
  title: 'Test Song'
  artist: Artist
  duration_ms: 10000
lines:
  - text: 'First second'
    start_ms: $start
    end_ms: 5000
    words:
      - text: "First "
        start_ms: $start
      - text: second
        start_ms: $word
  - text: Third line
    start_ms: 6000
    end_ms: 9000
plain: |
  First second
  Third line
"""
        return if(indentless)raw.lines().joinToString("\n"){s->if(s.startsWith("      "))s.drop(4) else if(s.startsWith("    "))s.drop(2)else if(s.startsWith("  - "))s.drop(2)else s}else raw
    }
    fun enhance(y:String?,l:String?=legacy)=CatalogueWordLyrics.enhance(l,y,"Test Song","Artist",10)
    val expected="[ar:Artist]\n[00:02.000]<00:02.000>First <00:02.500>second\n[00:06.000]Third line"
    val good=doc();check(enhance(good)==expected){enhance(good).toString()};check(enhance(doc(indentless=true))==expected)
    check(enhance(good,expected)==expected)
    check(enhance(null)==legacy);check(enhance(good,null)==null)
    val bad=listOf(good.replace("'1.0'","'2.0'"),good.replace("Artist","Other"),good.replace("duration_ms: 10000","duration_ms: 11001"),good.replace("  duration_ms:","  offset_ms: 300\n  duration_ms:"),good.replace("First second","Wrong song"),good.replace("text: second","text: third"),good.replace("start_ms: 2500","start_ms: 6000"),good.replace("start_ms: 2500","start_ms: 2000"),good.replace("start_ms: 2500","start_ms: -1"),good.replace("start_ms: 2500","start_ms: 2500\n        start_ms: 2600"),good.replace("text: second","text: *alias"),good.replace("text: second","text: !!java/object"),good.replace("text: second","text: '<00:02.500>second'"),good.replace("text: second","text: '[00:02.500]second'"),good.replace("end_ms: 5000","end_ms: 6500"),good.replace("start_ms: 2500","start_ms: 2500\n        end_ms: 8000"),good.replace("words:","words: []\n    words:"),good.replace("  title:","  title: wrong\n  title:"),"x".repeat(200001),good.replace("lines:","lines: []"))
    for(x in bad)check(enhance(x)==legacy){"Unexpected conversion: $x"}
    check(enhance(good,"[offset:1]\n$legacy")=="[offset:1]\n$legacy")
    check(enhance(good,legacy.replace("00:02.000","00:02.001"))==legacy.replace("00:02.000","00:02.001"))
    var count=0
    for(i in 0..999)for(delta in listOf(1L,100L,250L,999L,1234L)){
        val start=2000L;val w=2000+delta+i
        val result=enhance(doc(start,w,indentless=i%2==0))!!
        val cues=Lrc.parse(result);val line=WordLyrics.parse(cues[0])
        check(line.text=="First second"&&line.words.map{it.ms}==listOf(start,w)&&WordLyrics.parse(cues[1]).words.isEmpty())
        count++
    }
    println("PASS: $count precise word timing cases; indented/indentless lists, plain and legacy fallback, malformed metadata/timing/aliases rejected")
}
