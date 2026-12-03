package app.remix.player
fun main(){
    val plain="First line\nSecond line"
    check(PortableSettings.translationInput(plain)==listOf("First line","Second line"))
    check(PortableSettings.translationInput("[00:01.000]First line\n[00:02.000]Second line")==listOf("First line","Second line"))
    check(PortableSettings.translationInput("First line\r\n\r\nSecond line\n")==listOf("First line","Second line"))
    check(PortableSettings.translationInput("[00:02.000]<00:02.000>Первое <00:02.500>слово")==listOf("Первое слово"))
    check(PortableSettings.validateTranslation(plain,listOf("Первая строка","Вторая строка")))
    check(!PortableSettings.validateTranslation(plain,listOf("Первая строка")))
    check(!PortableSettings.validateTranslation(plain,listOf("x".repeat(500001),"y")))
    check(PortableSettings.translationInput("x\n".repeat(2001)).isEmpty())
    check(PortableSettings.translationInput("x".repeat(500001)).isEmpty())
    check(PortableSettings.translationInput("\n \t").isEmpty())
    repeat(2000){i->
        val text="First $i\n\nSecond $i"
        val rows=PortableSettings.translationInput(text)
        check(rows==listOf("First $i","Second $i"))
        check(PortableSettings.validateTranslation(text,listOf("Один $i","Два $i")))
        check(!PortableSettings.validateTranslation(text,listOf("Один $i")))
    }
    println("PASS: original failed plain-text reproduction, timed control, blank rows, word markup, backup validation, bounds and 6000 line-contract assertions")
}
