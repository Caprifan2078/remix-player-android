package app.remix.player

import java.io.IOException
import java.net.UnknownHostException
import java.net.SocketTimeoutException

fun main(){
    boundaryRegressions()
    var tick=1000L
    val cooldown=LyricRequestPlan.Cooldown{tick}
    check(!cooldown.blocked());cooldown.reject("3",wallNow=0);check(cooldown.blocked())
    tick=4249;check(cooldown.blocked());tick=4250;check(!cooldown.blocked())
    cooldown.reject("Wed, 21 Oct 2015 07:28:00 GMT",wallNow=1445412478000L)
    check(cooldown.blocked());tick+=2250;check(!cooldown.blocked())
    cooldown.reject(null,wallNow=0);tick+=60_249;check(cooldown.blocked());tick++;check(!cooldown.blocked())
    cooldown.reject("20",wallNow=0);cooldown.reject("1",wallNow=0)
    tick+=1250;check(cooldown.blocked());tick+=19000;check(!cooldown.blocked())
    cooldown.reject("999999999999999999999999",wallNow=0);check(cooldown.blocked())

    val paths=listOf("a","b","c")
    fun collect(load:(String,LyricRequestPlan.Budget)->List<Int>)=LyricRequestPlan.collect(paths,LyricRequestPlan.Budget(),load=load,stop={false})
    val partial=collect{p,_->when(p){"a"->listOf(1,2);"b"->throw IOException("broken");else->listOf(2,3)}}
    check(partial.rows==listOf(1,2,3)&&partial.incomplete)
    var calls=0
    val limited=collect{_,_->if(++calls==1)listOf(1)else throw LyricRequestPlan.HttpFailure(429)}
    check(limited.rows==listOf(1)&&limited.incomplete&&calls==2)
    calls=0
    check(runCatching{collect{_,_->calls++;throw UnknownHostException()}}.exceptionOrNull() is UnknownHostException&&calls==1)
    calls=0
    check(runCatching{collect{_,_->calls++;throw SocketTimeoutException()}}.exceptionOrNull() is SocketTimeoutException&&calls==2)
    var now=0L
    val timed=LyricRequestPlan.collect(paths,LyricRequestPlan.Budget(now={now},maxMillis=100),load={p,_->now+=if(p=="a")20 else 100;listOf(if(p=="a")1 else 2)},stop={false})
    check(timed.rows==listOf(1)&&timed.incomplete)
    var cancelled=false
    check(runCatching{LyricRequestPlan.collect(paths,LyricRequestPlan.Budget(cancelled={cancelled}),load={_,_->cancelled=true;listOf(1)},stop={false})}.exceptionOrNull() is InterruptedException)
    // A user cancellation during a failing HTTP read must not return partial results.
    cancelled=false
    check(runCatching{LyricRequestPlan.collect(paths,LyricRequestPlan.Budget(cancelled={cancelled}),seed=listOf(9),load={_,_->cancelled=true;throw LyricRequestPlan.HttpFailure(429)},stop={false})}.exceptionOrNull() is InterruptedException)
    repeat(1000){
        var stopped=false
        val error=runCatching{LyricRequestPlan.collect(paths,LyricRequestPlan.Budget(cancelled={stopped}),seed=listOf(9),load={_,_->stopped=true;throw LyricRequestPlan.HttpFailure(429)},stop={false})}.exceptionOrNull()
        check(error is InterruptedException)
    }
    check(runCatching{LyricRequestPlan.collect(paths,LyricRequestPlan.Budget(cancelled={true}),seed=listOf(9),priorFailure=LyricRequestPlan.HttpFailure(429),load={_,_->error("unexpected request")},stop={false})}.exceptionOrNull() is InterruptedException)
    val early=LyricRequestPlan.collect(paths,LyricRequestPlan.Budget(),load={p,_->if(p=="a")listOf(1)else error("extra request")},stop={it.isNotEmpty()})
    check(early.rows==listOf(1)&&!early.incomplete)
    check(collect{_,_->emptyList()}.let{it.rows.isEmpty()&&!it.incomplete})
    val seeded=LyricRequestPlan.collect(paths,LyricRequestPlan.Budget(),seed=listOf(9),priorFailure=IOException(),load={_,_->listOf(1)},stop={true})
    check(seeded.rows==listOf(9,1)&&seeded.incomplete)
    val capped=LyricRequestPlan.collect((1..10).map{it.toString()},LyricRequestPlan.Budget(),load={p,_->List(30){p.toInt()*100+it}},stop={false})
    check(capped.rows.size==60&&capped.incomplete)
    repeat(1000){n->val seen=mutableListOf<String>();val got=LyricRequestPlan.collect(listOf("a","a","b","c"),LyricRequestPlan.Budget(),load={p,_->seen.add(p);if(p=="b"&&n%2==0)throw IOException();listOf(p)},stop={false});check(seen==paths);check(got.incomplete==(n%2==0));check(got.rows==if(n%2==0)listOf("a","c")else paths)}
    println("PASS: partial pages, rate limits, offline, timeout, cancellation, exact early stop, empty response, seed, cap and 1000 mixed request sequences")
}

private fun boundaryRegressions(){
    repeat(1000){
        check(runCatching{LyricRequestPlan.collect(emptyList(),LyricRequestPlan.Budget(cancelled={true}),seed=listOf(1),load={_,_->error("network")},stop={false})}.exceptionOrNull() is InterruptedException)
        for(early in listOf(false,true)){
            var cancel=false
            check(runCatching{LyricRequestPlan.collect(listOf("a"),LyricRequestPlan.Budget(cancelled={cancel}),load={_,_->listOf(1)},stop={cancel=true;early})}.exceptionOrNull() is InterruptedException)
        }
        var now=0L
        val b=LyricRequestPlan.Budget(now={now},maxMillis=10)
        now=11
        check(LyricRequestPlan.collect(emptyList(),b,seed=listOf(1),load={_,_->error("network")},stop={false}).incomplete)
        var calls=0
        val capped=LyricRequestPlan.collect(List(7){"$it"},LyricRequestPlan.Budget(),load={_,_->listOf(++calls)},stop={false})
        check(calls==6&&capped.incomplete)
        val seeded=LyricRequestPlan.collect(listOf("a"),LyricRequestPlan.Budget(),seed=(1..60).toList(),load={_,_->error("unneeded request")},stop={false})
        check(seeded.rows.size==60&&seeded.incomplete)
        now=0
        val expired=LyricRequestPlan.collect(listOf("a"),LyricRequestPlan.Budget(now={now},maxMillis=10),load={_,_->listOf(1)},stop={now=11;true})
        check(expired.rows==listOf(1)&&expired.incomplete)
    }
    println("PASS: 7000 boundary checks: cancellation, expiry, path and seed cap")
}
