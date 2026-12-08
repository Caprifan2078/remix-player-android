package app.remix.player

import java.util.concurrent.Future
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit

/** One active request and at most one latest pending request. All producers are serialized. */
internal class FragmentRequestQueue : AutoCloseable {
    private val worker=ThreadPoolExecutor(1,1,0L,TimeUnit.MILLISECONDS,LinkedBlockingQueue<Runnable>(1))
    private var current:Future<*>?=null
    @Synchronized fun replace(task:()->Unit){
        cancel()
        if(!worker.isShutdown)current=worker.submit{task()}
    }
    @Synchronized fun cancel(){
        current?.cancel(true);current=null;worker.purge()
    }
    @Synchronized override fun close(){cancel();worker.shutdownNow()}
    internal fun pendingCount():Int=worker.queue.size
}
