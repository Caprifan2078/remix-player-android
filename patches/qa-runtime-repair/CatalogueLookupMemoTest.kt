package app.remix.player

private data class Response(val value:Int,val complete:Boolean)
fun main(){
    val cache=CatalogueLookupMemo<Response>({it.complete},{1L});var requests=0
    fun fetch(title:String="Song",artist:String="Singer",seconds:Long=180,complete:Boolean=true)=
        cache.getOrLoad(title,artist,seconds){Response(++requests,complete)}
    repeat(351){check(fetch().value==1)};check(requests==1)
    check(fetch(seconds=181).value==2)
    check(fetch(artist="Other").value==3)
    check(fetch(title="Other").value==4)
    check(fetch(title="Incomplete",complete=false).value==5)
    check(fetch(title="Incomplete").value==6)
    Thread.currentThread().interrupt()
    try{check(runCatching{fetch()}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    repeat(140){fetch(title="Evict$it")}
    val before=requests;fetch();check(requests==before+1)
    var normalizedCalls=0
    val normalized=CatalogueLookupMemo<Response>({it.complete},{1L},{title,artist->title.removeSuffix(".mp3").trim() to artist.trim()})
    check(normalized.getOrLoad("Song.mp3","Singer",180){Response(++normalizedCalls,true)}.value==1)
    check(normalized.getOrLoad("Song","Singer",180){Response(++normalizedCalls,true)}.value==1)
    check(normalizedCalls==1)
    check(normalized.getOrLoad("Song remix","Singer",180){Response(++normalizedCalls,true)}.value==2)
    check(normalized.getOrLoad("Song","Singer",181){Response(++normalizedCalls,true)}.value==3)
    val resumed=CatalogueLookupMemo<Response>({it.complete},{1L});var resumedCalls=0
    fun scanPhase(title:String,seconds:Long)=resumed.getOrLoad(title,"Singer",seconds){Response(++resumedCalls,true)}
    check(scanPhase("Song",180).value==1)
    // Same bounded cache after cancellation: equal requests reuse the result.
    check(scanPhase("Song",180).value==1 && resumedCalls==1)
    check(scanPhase("Song",181).value==2)
    var clock=100L;val sleeps=mutableListOf<Long>()
    val limiter=CatalogueLookupMemo<Int>({true},{1L})
    fun slot()=limiter.awaitRequestSlot({clock},{delay->sleeps.add(delay);clock+=delay})
    slot();check(sleeps.isEmpty())
    clock+=200;slot();check(sleeps==listOf(1300L)&&clock==1600L)
    clock+=1600;slot();check(sleeps.size==1)
    Thread.currentThread().interrupt()
    try{check(runCatching{slot()}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    val bounded=CatalogueLookupMemo<Int>({true},{it.toLong()});var calls=0
    repeat(2){bounded.getOrLoad("large","artist",1){calls++;2_000_001}}
    check(calls==2)
    bounded.getOrLoad("a","artist",1){1_500_000}
    bounded.getOrLoad("b","artist",1){1_500_000}
    bounded.getOrLoad("a","artist",1){calls++;1}
    check(calls==3)
    println("PASS: 351 duplicates, distinct metadata, incomplete retry, cancellation and bounded eviction")
}
