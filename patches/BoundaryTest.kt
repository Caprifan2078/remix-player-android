package app.remix.player
fun main(){
    fun merge(delta:Long,word:String="мир",repeat:Boolean=false):List<WhisperSegments.Segment>{
        val a=WhisperSegments.Segment(22000,24900,"Привет мир",listOf(22000,24100))
        val b=WhisperSegments.Segment(24000,26700,if(repeat)"мир мир снова" else "$word снова",if(repeat)listOf(24100+delta,24500,25200) else listOf(24100+delta,25200))
        return WhisperSegments.merge(listOf(WhisperSegments.Window(0,25000,listOf(a)),WhisperSegments.Window(23000,48000,listOf(b))))
    }
    check(merge(0).map{it.text}==listOf("Привет мир","снова")){merge(0).toString()}
    check(merge(40).last().text=="мир снова")
    check(merge(50).last().text=="мир снова")
    check(merge(350).last().text=="мир снова")
    check(merge(0,"свет").last().text=="свет снова")
    check(merge(0,repeat=true).last().text=="мир снова")
    repeat(2000){i-> val delta=(i%21*10).toLong();val result=merge(delta);check(result.last().text==if(delta==0L)"снова" else "мир снова");check(result.last().wordStarts.last()==25200L)}
    val cases=listOf("[Music]","(music)","[СПОКОЙНАЯ МУЗЫКА]","(applause)","[тишина]","(instrumental)","[смех]")
    for(cue in cases)check(WhisperSegments.parse("0\t100\t$cue",0,1000).isEmpty())
    val lyrics=listOf("Спокойная музыка","Music","[Music] I sing","(music) is my life","[неизвестное слово]","[Музыка и любовь]","[music)")
    for(text in lyrics)check(WhisperSegments.parse("0\t100\t$text",0,1000).size==1)
    println("PASS: 2000 overlap boundaries and 14 explicit annotation/real-text cases")
}
