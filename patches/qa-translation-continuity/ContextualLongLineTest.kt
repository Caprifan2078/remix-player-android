package app.remix.player
import kotlin.random.Random
private fun validUtf16(s:String):Boolean {
    var i=0
    while(i<s.length){if(s[i].isHighSurrogate()){if(i+1>=s.length||!s[i+1].isLowSurrogate())return false;i+=2}else{if(s[i].isLowSurrogate())return false;i++}}
    return true
}
fun main(args:Array<String>){
    val long="тест 🎵 ".repeat(200).trim()
    val requests=mutableListOf<String>()
    val got=ContextualLyricLines.translate(listOf("first",long,"last"),{requests.add(it);it})
    check(got==listOf("first",long,"last"))
    println("max request length=${requests.maxOf{it.length}}")
    if(requests.any{it.length>600}){println("FAIL request exceeds MAX_CHARS=600");kotlin.system.exitProcess(1)}
    check(args.contains("fixed"))
    val rng=Random(1741);var calls=0
    repeat(1500){i->
        val len=rng.nextInt(1,5001)
        val raw=when(i%3){0->"🎵".repeat(len);1->"я".repeat(len);else->List(len/2+1){if(it%3==0)"🎵" else "слово"}.joinToString(" ")}
        val progress=mutableListOf<Int>()
        val result=ContextualLyricLines.translate(listOf("before",raw,"after"),{s->check(s.length<=600&&validUtf16(s));calls++;s},{progress.add(it)})
        check(result==listOf("before",raw,"after")){"identity mismatch $i"}
        check(progress.last()==3&&progress.zipWithNext().all{it.first<it.second})
    }
    var interrupted=false
    try{ContextualLyricLines.translate(listOf(long),{Thread.currentThread().interrupt();it})}catch(e:InterruptedException){interrupted=Thread.currentThread().isInterrupted}finally{Thread.interrupted()}
    check(interrupted)
    check(ContextualLyricLines.translate(listOf("a","b"),{s->if(s.contains('\n'))"bad" else s.uppercase()})==listOf("A","B"))
    check(runCatching{ContextualLyricLines.translate(listOf(long),{" "})}.isFailure)
    println("PASS 1500 Unicode long-line cases, $calls bounded requests, cancellation, fallback, empty response rejection")
}
