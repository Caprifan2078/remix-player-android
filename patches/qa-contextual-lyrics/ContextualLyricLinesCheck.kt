fun main() {
    fun checkCase(name:String, block:()->Unit){ block(); println("PASS $name") }
    checkCase("context and blank stanza") { val calls=mutableListOf<String>(); val p=mutableListOf<Int>(); val result=ContextualLyricLines.translate(listOf("A","B","","A","C"),{calls.add(it);it.lowercase()}, {p.add(it)}); check(result==listOf("a","b","","a","c"));check(calls==listOf("A\nB","A\nC"));check(p==listOf(2,3,5)) }
    checkCase("lost newlines fallback") { val calls=mutableListOf<String>(); val result=ContextualLyricLines.translate(listOf("a","b"),{calls.add(it);if(it.contains('\n')) "merged" else it.uppercase()});check(result==listOf("A","B"));check(calls.size==3) }
    checkCase("no repeated line cache") { var i=0; val result=ContextualLyricLines.translate(listOf("same","","same"),{ "translation"+(++i) });check(result==listOf("translation1","","translation2")) }
    checkCase("six line cap") { val calls=mutableListOf<String>(); val result=ContextualLyricLines.translate(List(13){"a"},{calls.add(it);it});check(result.size==13);check(calls.map{it.lines().size}==listOf(6,6,1)) }
    checkCase("600 char cap") { val calls=mutableListOf<String>(); ContextualLyricLines.translate(listOf("a".repeat(400),"b".repeat(201)),{calls.add(it);it});check(calls.size==2) }
    checkCase("blank output rejected") { check(runCatching{ContextualLyricLines.translate(listOf("a"),{ " " })}.isFailure) }
    checkCase("CRLF normalized") { check(ContextualLyricLines.translate(listOf("a","b"),{"X\r\nY"})==listOf("X","Y")) }
    checkCase("exception propagates") { check(runCatching{ContextualLyricLines.translate(listOf("a"),{error("failure")})}.isFailure) }
    checkCase("interrupt propagates") { Thread.currentThread().interrupt();try{check(runCatching{ContextualLyricLines.translate(listOf("a"),{it})}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()} }
}
