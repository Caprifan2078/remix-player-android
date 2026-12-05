package app.remix.player
fun main(){
    val en=listOf("English cover","English version","на английском","английская версия","английский кавер","[ENG]","(en)","【English】")
    val ru=listOf("Russian cover","Russian version","на русском","русская версия","русский кавер","[RUS]","(ru)")
    val titles=listOf("Кукушка","Моя песня","Night Drive","Fairytale","Ёлка","Song 42")
    val knownRu=listOf("Это русская речь и много слов")
    val knownEn=listOf("This is an English line with many words")
    var count=0
    fun expect(title:String,known:List<String>?,lang:String){
        val actual=TranscriptReuse.language(title,known)
        check(actual==lang){"$title / $known: expected $lang got $actual"};count++
    }
    for(t in titles)for(e in en){
        expect("$t $e",null,"en")
        expect("$t $e",knownRu,"auto")
        expect("$t $e",knownEn,"auto")
        for(r in ru)expect("$t $e $r",null,"auto")
    }
    for(t in titles)for(r in ru){expect("$t $r",null,"ru");expect("$t $r",knownRu,"ru");expect("$t $r",knownEn,"auto")}
    for(t in listOf("England","Englishman","English versionsmith","version English","Friend [enemy]","Russia","Russian doll"))expect(t,null,"auto")
    expect("Кукушка",null,"ru");expect("Кукушка",knownEn,"auto");expect("English title",knownRu,"ru")
    println("PASS: $count explicit version, conflicting reference, and ordinary-title cases")
}
