package app.remix.player
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
fun main(){
    data class Song(val id:String,val group:String,val name:String)
    val songs=List(4000){Song("$it","$it","Песня $it")}
    val entered=CountDownLatch(1);val cancel=AtomicBoolean(false);val fail=AtomicBoolean(false)
    val index=LibrarySearch(songs,Song::id,Song::group){s->if(s.id=="0"&&!cancel.get()){entered.countDown();try{Thread.sleep(10000)}catch(e:InterruptedException){cancel.set(true);throw e}};listOf(s.name)}
    val worker=Thread{try{index.find("песня");fail.set(true)}catch(e:InterruptedException){cancel.set(true)}catch(t:Throwable){fail.set(true)}}
    worker.start();check(entered.await(5,TimeUnit.SECONDS))
    // browse must not acquire the monitor held by the ongoing find.
    val browseDone=CountDownLatch(1)
    val reader=Thread{try{check(index.browse().size==songs.size)}catch(t:Throwable){fail.set(true)}finally{browseDone.countDown()}}
    reader.start();check(browseDone.await(1,TimeUnit.SECONDS)){"Browsing blocked by first search"}
    worker.interrupt();worker.join(3000);reader.join(3000)
    check(!worker.isAlive&&cancel.get()&&!fail.get())
    check(index.find("песня").size==songs.size)
    check(index.find("песня 1234").keys==setOf("1234"))
    check(index.browse().size==songs.size)
    println("PASS: browsing independent of running index; interrupted lazy initialization recovers; 4000 tracks searchable")
}
