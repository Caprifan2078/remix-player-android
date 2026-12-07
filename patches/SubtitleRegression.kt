package app.remix.player
fun main(){
 val raw="[00:01.000]<00:01.000>Первое <00:06.500>длинное <00:09.250>слово\n[00:12.000]Следующая строка"
 val s=SubtitleExport.srt(raw)
 check("00:00:01,000 --> 00:00:10,250" in s){"Long timed line lost its final word: $s"}
 val last=SubtitleExport.srt("[offset:200]\n[00:01]<00:01>First <00:10.500>last")
 check("00:00:01,200 --> 00:00:11,700" in last){last}
 val bounded=SubtitleExport.srt("[00:01]<00:01>first <00:09>late\n[00:08]next")
 check("00:00:01,000 --> 00:00:07,000" in bounded){bounded}
 check("00:00:02,100 --> 00:00:08,100" in SubtitleExport.srt("[offset:100]\n[00:01]Hello\n[00:02]World\n[00:10]Again"))
 val negative=SubtitleExport.srt("[offset:-2000]\n[00:01]<00:01>First <00:10>last")
 check("00:00:00,000 --> 00:00:09,000" in negative){negative}
 val bilingual=SubtitleExport.srt(raw,listOf("First long word","Next line"))
 check(bilingual.lineSequence().filter{it.contains("-->")}.toList()==s.lineSequence().filter{it.contains("-->")}.toList())
 check("Первое длинное слово\nFirst long word" in bilingual && "Следующая строка\nNext line" in bilingual)
 val sameTime=SubtitleExport.srt("[00:01]One\n[00:01]Two",listOf("Один","Два"))
 check("One\nОдин\nTwo\nДва" in sameTime)
 check(runCatching{SubtitleExport.srt(raw,listOf("wrong count"))}.isFailure)
 val draftSource=(listOf("[00:00.010]<00:00.011>Тихий <00:00.980>звук") +
     (1..10).map { "[00:%02d.120]line %d".format(java.util.Locale.ROOT,it,it) }).joinToString("\n")
 val draft=SubtitleDraft(draftSource)
 check(draft.size==11 && draft.text(0)=="Тихий звук" && draft.lrc()==draftSource)
 draft.update(10,"Last verse")
 check(draft.start(10)==10120L && draft.lrc().lines().last()=="[00:10.120]Last verse")
 check(draft.lrc().lines().first()==draftSource.lines().first())
 draft.update(0,"Тихий стук")
 check(draft.lrc().lines().first()=="[00:00.010]<00:00.011>Тихий <00:00.980>стук")
 draft.update(0,"Тихий резкий стук")
 check(draft.lrc().lines().first()=="[00:00.010]Тихий резкий стук")
 draft.update(0,"Новые слова")
 check(draft.lrc().lines().first()=="[00:00.010]Новые слова")
 val beforeInvalid=draft.lrc()
 for (invalid in listOf("", " ".repeat(2),"a\nb","[00:00]x","x<00:01>","a".repeat(1001))) {
     check(runCatching { draft.update(0,invalid) }.isFailure && draft.lrc()==beforeInvalid)
 }
 draft.update(0,"Тихий звук")
 check(draft.lrc().lines().first()==draftSource.lines().first())
 val rendered=SubtitleExport.srt(draft.lrc())
 check("00:00:10,120 -->" in rendered && "Last verse" in rendered)
 println("PASS: ASR draft review, last row, timestamps, word markers, invalid edits, revert and SRT")
 println("PASS: SRT long word-timed cues, final line, offset, next cue boundaries and ordinary cap")
}
