package app.remix.player

fun main(){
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
