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
    for(cue in cases){
        check(WhisperSegments.parse("0\t100\t$cue",0,1000).size==1)
        check(WhisperSegments.parse("0\t100\t$cue",0,1000,omitSoundCues=true).isEmpty())
    }
    val lyrics=listOf("Спокойная музыка","Music","[Music] I sing","(music) is my life","[неизвестное слово]","[Музыка и любовь]","[music)")
    for(text in lyrics)check(WhisperSegments.parse("0\t100\t$text",0,1000,omitSoundCues=true).size==1)
    val legacy="0\t100\tПривет мир\n100\t200\t[музыка]\n-1\t1\tbad\n300\t999999999\tbad\n"
    val seg=WhisperSegments.parse(legacy,25000,25000)
    check(seg.size==2&&seg[0].startMs==25000L&&seg[1].endMs==27000L)
    check(WhisperSegments.lrc(seg).contains("(музыка)"))
    repeat(1000){i->
        val cue=cases[i%cases.size];val lyric=lyrics[i%lyrics.size];val native="0\t100\t$cue\n100\t200\t$lyric"
        check(WhisperSegments.parse(native,25000,25000).size==2)
        val cleaned=WhisperSegments.parse(native,25000,25000,omitSoundCues=true)
        check(cleaned.size==1&&cleaned.single().startMs==26000L&&cleaned.single().endMs==27000L)
    }
    println("PASS: 2000 overlap boundaries, 2000 parser-mode checks, and explicit annotation/real-text cases")
}
