package app.remix.player
import java.security.MessageDigest
import kotlin.random.Random

// Exact legacy key and restore expression from PR173 MainActivity.
private fun key(uri:String,raw:String)=MessageDigest.getInstance("SHA-256").digest((uri+"\u0000"+raw).toByteArray()).joinToString(""){"%02x".format(it.toInt() and 255)}
private fun oldRestore(own:String,ratio:Double?,original:String)=own.ifBlank{if(ratio!=null)TimeStretch.lyrics(original,ratio)else ""}
fun main(args:Array<String>){
    val fixed=args.contains("fixed")
    fun resolve(own:String,ratio:Double?,original:String)=if(fixed)TranslationContinuity.restoreRaw("r","o",ratio,own,original)else oldRestore(own,ratio,original)
    val tests=linkedMapOf<String,()->Unit>(
        "backup inherited lyrics key" to {
            val original="[00:10.000]Первая\n[00:20.000]Вторая";val own="Первая\nВторая"
            val raw=LyricVersionCache().resolve("r","o",1.25,own,original).raw
            val restored=resolve(own,1.25,original)
            check(PortableSettings.validateTranslation(raw,listOf("First","Second")))
            check(key("r",raw)==key("r",restored)){"translation restored under different key"}
        },
        "backup mixed LRC validates" to {
            val original="Вступление\n[00:10.000]Куплет";val own="Вступление\nКуплет"
            val raw=LyricVersionCache().resolve("r","o",1.25,own,original).raw
            val rows=listOf("Verse")
            check(PortableSettings.validateTranslation(raw,rows))
            check(PortableSettings.validateTranslation(resolve(own,1.25,original),rows)){"valid exported translation rejected on restore"}
        },
        "shift preserves manual translation" to {
            val before="[00:10.000]<00:10.000>Привет\n[00:20.000]Мир"
            val after=LyricDocument.shift(before,1000);val values=listOf("Hello (edited)","World")
            val translations=mutableMapOf(key("t",before) to values)
            if(fixed&&TranslationContinuity.canCarry(before,after,values))translations.putIfAbsent(key("t",after),values)
            check(translations[key("t",after)]==values){"translation inaccessible after shift"}
        },
        "reject changed content or order" to {
            val a="[00:10]А\n[00:20]Б";val rows=listOf("A","B")
            check(!TranslationContinuity.canCarry(a,"[00:10]Б\n[00:20]А",rows))
            check(!TranslationContinuity.canCarry(a,"[00:10]А\n[00:20]В",rows))
            check(!TranslationContinuity.canCarry(a,"[00:10]А",rows))
            check(!TranslationContinuity.canCarry(a,a,listOf("A")))
            val shifted=LyricDocument.shift(a,500)
            check(TranslationContinuity.canCarry(a,shifted,rows))
            check(!TranslationContinuity.canCarry(a,shifted,rows,destinationExists=true))
            check(!TranslationContinuity.canCarry(a,a,rows))
        }
    )
    var fail=0
    for((name,test) in tests){try{test();println("PASS $name")}catch(e:Throwable){fail++;println("FAIL $name: ${e.message}")}}
    if(fixed){
        val r=Random(174); val cache=LyricVersionCache(); var carries=0;var rejects=0
        repeat(2000){i->
            val lines=List(r.nextInt(1,12)){j->"Строка $i/$j 🎵"}
            val raw=lines.mapIndexed{j,s->"[00:${(j+10).toString().padStart(2,'0')}.000]$s"}.joinToString("\n")
            val ratio=r.nextDouble(.4,1.8);val own=when(i%4){0->"";1->lines.joinToString("\n");2->raw;else->"Другие слова"}
            check(TranslationContinuity.restoreRaw("r","o",ratio,own,raw)==cache.resolve("r","o",ratio,own,raw).raw)
            val rows=PortableSettings.translationInput(raw).map{"Translated $it"};val shifted=LyricDocument.shift(raw,r.nextLong(-5000,5001))
            check(TranslationContinuity.canCarry(raw,shifted,rows));carries++
            check(!TranslationContinuity.canCarry(raw,shifted.replace(lines.last(),"Changed $i"),rows));rejects++
        }
        println("PASS 2000 restore resolutions, $carries timing-only carries, $rejects text-change rejections")
    }
    println("RESULT ${tests.size-fail}/${tests.size} groups; fixed=$fixed")
    if(fail!=0)kotlin.system.exitProcess(1)
}
