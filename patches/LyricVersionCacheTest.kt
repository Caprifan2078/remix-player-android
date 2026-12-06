package app.remix.player
import kotlin.math.roundToLong

fun main(){
    offsetPlaybackRegression()
    val cache=LyricVersionCache(4)
    val original="[00:04.000]<00:04.000>Первое <00:05.000>второе\n[00:08.000]Следующая строка"
    val fast=cache.resolve("remix","original",1.25,"",original)
    check(fast.raw==TimeStretch.lyrics(original,1.25))
    check(Lrc.parse(fast.raw).map{it.ms}==listOf(3200L,6400L))
    check(cache.resolve("remix","original",1.25,"",original)===fast)
    check(cache.resolve("remix","original",.8,"",original).raw!=fast.raw)
    check(cache.resolve("remix","original",null,"",original).raw.isEmpty())
    check(cache.originalWords("remix","original","",original)=="Первое второе\nСледующая строка")
    check(cache.originalWords("original","original","",original)==null)
    check(cache.originalWords("remix","original","Мой текст",original)==null)
    check(cache.resolve("remix","original",1.25,"Мой текст",original).raw=="Мой текст")
    check(cache.resolve("remix","original",Double.NaN,"",original).raw.isEmpty())
    val words=LyricDocument.plain(original)
    check(cache.resolve("remix","original",1.25,words,original).raw==fast.raw)
    check(cache.resolve("remix","original",null,words,original).raw==words)
    check(cache.resolve("remix","original",1.25,"Other text",original).raw=="Other text")
    check(cache.resolve("remix","original",1.25,original,original).raw==original)
    check(cache.resolve("remix","original",1.25,words,original.replace("Следующая","Другая")).raw==words)
    check(cache.resolve("original","original",1.25,words,original).raw==words)
    check(LyricVersionCache.preserveTiming(original,words)==original)
    check(LyricVersionCache.preserveTiming(original,words.replace("\n","\r\n"))==original)
    check(LyricVersionCache.preserveTiming(original,"Другие слова")==null)
    check(LyricVersionCache.preserveTiming(original,fast.raw)==fast.raw)
    check(LyricVersionCache.preserveTiming("",words)==words)
    println("PASS 11 timing preservation and safe inheritance checks")
    repeat(2000){i->
        val a="[00:04.000]Строка $i"
        val b="[00:08.000]Строка $i"
        val first=cache.resolve("r","o",1.25,"",a)
        check(cache.resolve("r","o",1.25,"",a)===first)
        val edited=cache.resolve("r","o",1.25,"",b)
        check(edited.revision!=first.revision&&Lrc.parse(edited.raw).single().ms==6400L)
        check(cache.resolve("r","o",1.25,"",b)===edited)
        check(cache.resolve("r","new",1.25,"",b).revision!=edited.revision)
    }
    val e=cache.resolve("evict","o",1.0,"",original)
    repeat(4){cache.resolve("other$it","o",1.0,"",original)}
    check(cache.resolve("evict","o",1.0,"",original)!==e)
    println("PASS: 2000 version lyric cache invalidation cycles, exact retiming, own-text priority and bounded eviction")
}

private fun offsetPlaybackRegression(){
    val source="[00:10.000]<00:10.000>One [offset:1000]\n[00:20.000]Two"
    val expectedText="One [offset:1000]\nTwo"
    check(Lrc.offset(source)==0L){"literal lyric offset changed playback: ${Lrc.offset(source)}"}
    check(Lrc.parse(source).map{it.ms}==listOf(10000L,20000L))
    check(WordLyrics.parse(Lrc.parse(source).first()).words.single().ms==10000L)
    check(LyricDocument.plain(source)==expectedText)
    val shifted=LyricDocument.shift(source,500)
    check(Lrc.parse(shifted).map{it.ms}==listOf(10500L,20500L))
    check(LyricDocument.plain(shifted)==expectedText)
    check(WordLyrics.parse(Lrc.parse(shifted).first()).words.single().ms==10500L)
    val sped=TimeStretch.lyrics(source,1.25)
    check(Lrc.parse(sped).map{it.ms}==listOf(8000L,16000L))
    check(WordLyrics.parse(Lrc.parse(sped).first()).words.single().ms==8000L)
    check(LyricDocument.plain(sped)==expectedText)
    val cache=LyricVersionCache()
    check(cache.resolve("r","o",1.25,"",source).raw==sped)
    var cases=0
    for(i in -100..100)for(tag in listOf("[offset:$i]","[OFFSET: $i ]","  [offset: $i]  ","\t[Offset:$i\t]","\u00a0[Offset:$i]\u00a0"))for(eol in listOf("\n","\r\n")){
        val raw=tag+eol+source.replace("\n",eol)
        check(Lrc.offset(raw)==i.toLong())
        val parsed=Lrc.parse(raw)
        check(parsed.map{it.ms}==listOf(10000L+i,20000L+i))
        check(WordLyrics.parse(parsed.first()).words.single().ms==10000L+i)
        val adjusted=LyricDocument.shift(raw,500)
        check(Lrc.offset(adjusted)==i+500L)
        check(LyricDocument.plain(adjusted)==expectedText)
        val derived=TimeStretch.lyrics(raw,1.25)
        val expected=listOf(10000L+i,20000L+i).map{(it/1.25).roundToLong()}
        check(Lrc.offset(derived)==0L)
        check(Lrc.parse(derived).map{it.ms}==expected)
        check(WordLyrics.parse(Lrc.parse(derived).first()).words.single().ms==expected.first())
        check(LyricDocument.plain(derived)==expectedText)
        check(derived.contains("One [offset:1000]"))
        cases++
    }
    check(Lrc.offset("[offset:999999999999999999999]\n$source")==0L)
    check(Lrc.offset("[offset:0]\n[offset:1000]\n$source")==0L)
    check(Lrc.offset("[offset:bad]\n$source")==0L)
    check(Lrc.offset("untimed [offset:1000]\n$source")==0L)
    check(Lrc.offset("[offset:1000] annotation\n$source")==0L)
    println("PASS $cases offset/CRLF cases; playback, word timing, plain lyrics, global shift, remix inheritance, malformed and duplicate metadata")
}
