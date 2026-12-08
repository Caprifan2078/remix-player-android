package app.remix.player
fun main() {
    var passed=0;var failed=0
    fun test(name:String,block:()->Unit){try{block();passed++;println("PASS $name")}catch(e:Throwable){failed++;println("FAIL $name: ${e.message}")}}
    fun body(s:String)=s.substringAfter("\n").substringAfter("\n").trimEnd('\n')
    test("same-time distinct bilingual pairs"){
        val s=SubtitleExport.srt("[00:01.000]Hello\n[00:01.000]Hi",listOf("Привет","Привет"))
        check(body(s)=="Hello\nПривет\nHi\nПривет"){"actual: ${body(s).replace("\n"," | ")}"}
    }
    test("same-time distinct translations for same original"){
        val s=SubtitleExport.srt("[00:01.000]Hello\n[00:01.000]Hello",listOf("Привет","Здравствуйте"))
        check(body(s)=="Hello\nПривет\nHello\nЗдравствуйте"){"actual: ${body(s).replace("\n"," | ")}"}
    }
    test("identity translation stays bilingual"){
        val s=SubtitleExport.srt("[00:01.000]OK",listOf("OK"));check(body(s)=="OK\nOK"){"actual: ${body(s)}"}
    }
    test("reject or sanitize embedded blank lines from imported translations"){
        val raw="[00:01.000]Hello\n[00:05.000]World"
        val translation=listOf("Привет\n\n99\n00:10:00,000 --> 00:10:01,000\nЛишний блок","Мир")
        if (true){ // Direct export boundary; backup validation is audited separately.
            val exported=SubtitleExport.srt(raw,translation)
            val blocks=exported.trim().split(Regex("\\r?\\n\\r?\\n"))
            check(blocks.size==2){"validated input creates ${blocks.size} SRT blocks instead of 2"}
        }
    }
    test("reject mismatched translation count"){check(runCatching{SubtitleExport.srt("[00:01.000]One\n[00:05.000]Two",listOf("Один"))}.isFailure)}
    test("late word and no overlap"){
        val s=SubtitleExport.srt("[00:01.000]<00:01.000>One <00:09.000>two\n[00:10.000]Three",listOf("Один два","Три"))
        check(s.contains("00:00:01,000 --> 00:00:10,000"));check(s.contains("00:00:10,000 --> 00:00:14,000"))
    }
    test("monolingual duplicate removal stays unchanged"){check(body(SubtitleExport.srt("[00:01.000]Hello\n[00:01.000]Hello"))=="Hello")}
    test("offset affects cue and word exactly once"){
        val s=SubtitleExport.srt("[offset: 500]\n[00:01.000]<00:01.000>One\n[00:05.000]Two",listOf("Один","Два"));check(s.contains("00:00:01,500 --> 00:00:05,500"))
    }
    test("1000 deterministic separated bilingual cues"){
        val random=kotlin.random.Random(173)
        repeat(1000){n->
            val first=random.nextInt(1,59)
            val raw="[00:${first.toString().padStart(2,'0')}.000]Line $n\n[01:00.000]Other $n"
            val s=SubtitleExport.srt(raw,listOf("Строка $n","Другая $n"));check(s.contains("Line $n\nСтрока $n"));check(s.contains("Other $n\nДругая $n"));check(s.trim().split("\n\n").size==2)
        }
    }
    println("RESULT: $passed passed groups, $failed failed groups")
    if(failed>0)kotlin.system.exitProcess(1)
}
