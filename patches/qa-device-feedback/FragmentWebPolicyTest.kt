package app.remix.player
import java.io.IOException
fun main(){
 var now=1000L;val policy=FragmentWebPolicy{now};var brave=0;var duck=0
 check(policy.search({brave++;listOf("brave")},{duck++;listOf("duck")})==listOf("brave"));check(brave==1&&duck==0)
 check(policy.search<String>({brave++;throw FragmentWebPolicy.RateLimited()},{duck++;listOf("duck")})==listOf("duck"))
 repeat(100){check(policy.search({brave++;listOf("brave")},{duck++;listOf("duck")})==listOf("duck"))};check(brave==2&&duck==101)
 now+=60001;check(policy.search({brave++;emptyList()},{duck++;listOf("fallback")})==listOf("fallback"));check(brave==3)
 check(policy.search<String>({throw IOException("offline")},{listOf("fallback")})==listOf("fallback"))
 check(runCatching{policy.search<String>({throw InterruptedException()},{error("must not call fallback")})}.exceptionOrNull() is InterruptedException)
 check(runCatching{policy.search<String>({throw IOException("one")},{throw IOException("two")})}.exceptionOrNull() is IOException)
 check(runCatching{policy.search<String>({throw IOException("primary blocked")},{emptyList()})}.exceptionOrNull() is IOException)
 val urls=listOf("https://example.org/song?a=1","https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fsong%3Fa%3D1&rut=abc")
 for(u in urls)check(FragmentWebPolicy.destination(u)?.toString()=="https://example.org/song?a=1")
 for(u in listOf("http://example.org","javascript:alert(1)","https://example.org@bad.org/","https://duckduckgo.com/l/?uddg=file%3A%2F%2Fabc","https://duckduckgo.com/l/?uddg=https%3A%2F%2Fbad.org%3A9999%2F","https://duckduckgo.com/l/?uddg=https%3A%2F%2Fok.org&uddg=https%3A%2F%2Fbad.org","https://duckduckgo.com/l/?uddg=%ZZ"))check(FragmentWebPolicy.destination(u)==null){u}
 println("PASS fallback, cooldown, cancellation and safe redirect cases")
}
