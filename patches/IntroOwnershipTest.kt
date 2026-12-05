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
    // Decoder seeks and muted buffering must not be mistaken for heard audio.
    repeat(10000){i->
        val p=1000L+i
        h.clear()
        h.note("a","b",p,.7f,true)
        h.note("a","b",p+5000,0f,true)
        h.note("a","b",p+9000,1f,false)
        check(h.forwardTarget("a","b",0,p+9000)==p)
        check(h.forwardTarget("a","b",0,p-100)==p-100)
        check(h.forwardTarget("a","c",0,p+9000)==null)
        check(h.forwardTarget("a","b",p-40,p+9000)==null)
        check(h.forwardTarget("a","b",0,-1)==null)
        check(h.forwardTarget("a","b",-1,p)==null)
        check(h.take("a","b",0)==p)
        check(h.forwardTarget("a","b",0,p+9000)==null)
    }
    println("PASS: 100000 invalid ownership checks + 20000 valid handoff assertions + 80000 audible correction checks")
}
