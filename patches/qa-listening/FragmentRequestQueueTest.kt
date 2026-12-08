package app.remix.player
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.Executors

private fun waitIgnoringInterrupt(latch:CountDownLatch){
    while(true)try{check(latch.await(10,TimeUnit.SECONDS));return}catch(_:InterruptedException){}
}
fun main(){
    // Reproduce the original executor's retention while a request ignores interruption.
    val original=Executors.newSingleThreadExecutor()
    val entered=CountDownLatch(1);val release=CountDownLatch(1)
    original.submit{entered.countDown();waitIgnoringInterrupt(release)}
    check(entered.await(5,TimeUnit.SECONDS));var previous:java.util.concurrent.Future<*>?=null
    try{
        repeat(10000){previous?.cancel(true);previous=original.submit{}}
        previous?.cancel(true)
        check(original.shutdownNow().size==10000){"baseline backlog did not reproduce"}
    }finally{release.countDown();original.shutdownNow()}
    println("PASS baseline retained 10000 cancelled tasks")
    repeat(5){
        val q=FragmentRequestQueue();val start=CountDownLatch(1);val unblock=CountDownLatch(1);val newest=CountDownLatch(1);val stale=AtomicInteger(0)
        try{
            q.replace{start.countDown();waitIgnoringInterrupt(unblock)}
            check(start.await(5,TimeUnit.SECONDS))
            repeat(10000){q.replace{stale.incrementAndGet()};check(q.pendingCount()<=1)}
            q.replace{newest.countDown()};check(q.pendingCount()==1)
            unblock.countDown();check(newest.await(5,TimeUnit.SECONDS));check(stale.get()==0)
        }finally{unblock.countDown();q.close()}
    }
    repeat(100){
        val q=FragmentRequestQueue();val start=CountDownLatch(1);val release=CountDownLatch(1);val executed=AtomicInteger(0)
        try{q.replace{start.countDown();waitIgnoringInterrupt(release)};check(start.await(5,TimeUnit.SECONDS));q.replace{executed.incrementAndGet()};q.cancel();check(q.pendingCount()==0);q.replace{executed.incrementAndGet()};q.close();q.replace{executed.incrementAndGet()};release.countDown();check(q.pendingCount()==0);check(executed.get()==0)}finally{release.countDown();q.close()}
    }
    println("PASS 50000 replacements, at most one queued task, only newest runs; 100 cancel/close cases")
}
