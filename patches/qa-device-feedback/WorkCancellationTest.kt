package app.remix.player
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
fun main(){
    val gate=WorkGate()
    repeat(200){
        val t=gate.begin("test"){true}!!
        check(gate.acceptsProgress(t))
        val entered=CountDownLatch(1);val exited=CountDownLatch(1)
        val worker=Thread{
            check(gate.enter(t));entered.countDown()
            try{Thread.sleep(10000);error("not interrupted")}catch(_:InterruptedException){check(t.cancelled)}finally{gate.leave(t);exited.countDown()}
        }
        worker.start();check(entered.await(2,TimeUnit.SECONDS));gate.cancel(t)
        check(!gate.acceptsProgress(t));check(exited.await(2,TimeUnit.SECONDS));worker.join()
        check(gate.finish(t){});val next=gate.begin("next"){true}!!
        check(!gate.acceptsProgress(t)&&gate.acceptsProgress(next));gate.cancel(t);check(!next.cancelled);check(gate.finish(next){})
    }
    println("PASS 200 interrupted worker and stale progress cycles")
}
