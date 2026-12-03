package app.remix.player

fun main(){
    val huge="а ".repeat(1_000_000)
    val bad=runCatching{LyricSync.Session(listOf(huge),86_400_000)}.exceptionOrNull()
    check(bad is IllegalArgumentException){"oversized transcript: ${bad?.javaClass?.simpleName}"}
    val many="a ".repeat(70_000)
    check(runCatching{LyricSync.Session(listOf(many),86_400_000)}.exceptionOrNull() is IllegalArgumentException)
    val line=LyricSync.Session(listOf(many),86_400_000,true)
    check(line.total==1&&line.nextWord==many&&line.mark(86_400_000)&&line.build()=="[1440:00.000]$many")
    val words=LyricSync.Session(listOf("Привет, мир!","...","Again"),86_400_000)
    check(words.total==3&&words.nextWord=="Привет,"&&words.mark(0)&&words.mark(43_200_000)&&words.mark(86_400_000))
    check(words.build()=="[00:00.000]<00:00.000>Привет, <720:00.000>мир!\n...\n[1440:00.000]<1440:00.000>Again")
    check(words.undo()==86_400_000L&&words.build()==null&&words.mark(86_399_999))
    check(LyricSync.Session(listOf("а ".repeat(8000)),86_400_000).total==8000)
    check(runCatching{LyricSync.Session(listOf("а ".repeat(8001)),86_400_000)}.exceptionOrNull() is IllegalArgumentException)
    check(runCatching{LyricSync.Session(List(1001){"a"},86_400_000,true)}.exceptionOrNull() is IllegalArgumentException)
    println("PASS: oversized text rejected, 24-hour timestamps, exact 8000-word/1000-line bounds, line-mode large text")
}
