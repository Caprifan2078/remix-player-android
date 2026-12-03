package app.remix.player

fun main(){
    val invalid=listOf("" to "b", "a" to "", " " to "b", "a" to "a", "a" to "\t")
    val h=HeardIntro()
    var failures=0
    repeat(10000){i->
        val pos=1000L+i
        for((from,to) in invalid){
            h.note("a","b",pos,.8f,true)
            h.note(from,to,0,0f,false)
            if(h.take("a","b",0)!=null)failures++
            h.note("a","b",pos,.8f,true)
            h.note(from,to,pos+200,.8f,true)
            h.note("a","b",pos-500,.8f,true)
            if(h.take("a","b",0)!=pos-500)failures++
        }
        h.note("a","b",pos,.8f,true)
        h.note("a","b",pos-500,0f,false)
        check(h.take("a","b",0)==pos)
        check(h.take("a","b",0)==null)
    }
    check(failures==0){"$failures stale ownership failures"}
    println("PASS: 100000 invalid ownership checks + 20000 valid handoff assertions")
}
