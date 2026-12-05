package app.remix.player
fun main(){
    val srt="1\r\n00:00:02,123 --> 00:00:04,000\r\n<i>Привет</i> мир\r\n\r\n2\r\n00:00:07,500 --> 00:00:10,000\r\nNext\r\nline"
    val vtt="WEBVTT\n\nNOTE test\ncomment\n\ncue-id\n00:02.000 --> 00:04.000 align:start\n<c.green>One <00:02.500>two <00:03.750>three</c>\n\n00:05.000 --> 00:07.000\nFour &amp; five"
    fun load(s:String,name:String?=null,duration:Long?=null)=SubtitleFileImport.decode(s.toByteArray(),name,durationMs=duration)
    val a=load(srt);check(a.format==SubtitleFileImport.Format.SRT&&a.raw=="[00:02.123]Привет мир\n[00:07.500]Next line"&&a.cues==2&&a.wordMarkers==0)
    val b=load(vtt);check(b.format==SubtitleFileImport.Format.VTT&&b.raw=="[00:02.000]One <00:02.500>two <00:03.750>three\n[00:05.000]Four & five"&&b.wordMarkers==2)
    val cues=Lrc.parse(b.raw);check(cues.map{it.ms}==listOf(2000L,5000L));check(WordLyrics.parse(cues[0]).words.map{it.ms}==listOf(2500L,3750L));check(WordLyrics.parse(cues[1]).words.isEmpty())
    check(load("Plain text\nordinary line").raw=="Plain text\nordinary line")
    val lrc="[00:01.234]<00:01.234>One <00:02.100>two";check(load(lrc).raw==lrc)
    val bad=listOf(srt.replace("00:00:07,500","00:00:03,500"),srt.replace("00:00:04,000","00:00:01,000"),srt.replace("00:00:04,000","00:00:60,000"),vtt.replace("00:03.750","00:04.000"),vtt.replace("00:03.750","00:02.300"),vtt.replace("three</c>","</c>"),vtt.replace("One ","[00:01.000]One "),vtt.replace("One ","[OFFSET:90000]One "),vtt.replace("One ","&lt;00:01.000&gt;One "),vtt.replace("WEBVTT","WEBVTT\nX-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:900000"))
    for(raw in bad)check(runCatching{load(raw)}.isFailure){raw}
    check(runCatching{load(srt,duration=9999)}.isFailure)
    check(runCatching{load("broken subtitle","x.srt")}.isFailure);check(runCatching{load("broken subtitle","x.vtt")}.isFailure)
    var count=0
    for(i in 0..999)for(delta in listOf(1L,100L,250L,999L,1234L)){
        val start=1000L+i*10000;val end=start+3000;val w=start+delta
        fun clock(t:Long)="%02d:%02d:%02d.%03d".format(java.util.Locale.ROOT,t/3600000,t/60000%60,t/1000%60,t%1000)
        val raw="WEBVTT\n\n${clock(start)} --> ${clock(end)}\nBegin <${clock(w)}>word"
        val r=load(raw);val c=Lrc.parse(r.raw).single();check(c.ms==start&&WordLyrics.parse(c).words.single().ms==w&&r.wordMarkers==1);count++
    }
    println("PASS: $count timed cue imports, exact milliseconds, real LRC renderer, ordinary text identity, malformed/overlap/offset/duration rejection")
}
