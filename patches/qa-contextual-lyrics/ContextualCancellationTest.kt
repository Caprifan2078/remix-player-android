fun main(){
    fun cancelled(name:String,block:()->Unit){
        try{val e=runCatching(block).exceptionOrNull();check(e is InterruptedException&&Thread.currentThread().isInterrupted){"$name: $e"}}
        finally{Thread.interrupted()}
    }
    var count=0
    for(n in 1..6)for(variant in 0..99){
        val lines=List(n){"line $it $variant"}
        var published=0
        cancelled("last request $n/$variant") { ContextualLyricLines.translate(lines,{Thread.currentThread().interrupt();it},{published++}) }
        check(published==0);count++
        cancelled("last progress $n/$variant") { ContextualLyricLines.translate(lines,{it},{Thread.currentThread().interrupt()}) };count++
        var calls=0
        if(n>1){
            published=0
            cancelled("fallback final $n/$variant") {ContextualLyricLines.translate(lines,{calls++;if(calls==n+1)Thread.currentThread().interrupt();if(calls==1)"merged" else it},{published++})}
            check(calls==n+1&&published==0);count++
        }
    }
    cancelled("blank final progress"){ContextualLyricLines.translate(listOf(" "),{error("request")},{Thread.currentThread().interrupt()})};count++
    println("PASS $count cancellation cases")
    repeat(1000){i->val lines=List(i%23+1){if(it%7==3)"" else "Line $it"};check(ContextualLyricLines.translate(lines,{it.lowercase()})==lines.map{it.lowercase()})}
    println("PASS 1000 normal translation sequences")
}
