package app.remix.player

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class CatalogueScanCheckpointTest {
    @Test fun roundTripAndCorruptionDoNotApplyLyrics(){
        val file=File(InstrumentationRegistry.getInstrumentation().targetContext.cacheDir,"catalogue-checkpoint-test.json")
        file.delete()
        try {
            val a=LibraryLyricsPlan.Track("a","Нас не догонят","Тату","a",null,"","")
            val b=LibraryLyricsPlan.Track("b","Song","Artist","b",1.1,"old","old")
            val rows=listOf(LibraryLyricsPlan.Result(a,LibraryLyricsPlan.Status.WORDS,"Строка\nещё"))
            assertTrue(CatalogueScanCheckpoint.save(file,listOf(a,b),rows))
            val loaded=CatalogueScanCheckpoint.load(file)!!
            assertEquals(listOf(a,b),loaded.tracks)
            assertEquals(rows,loaded.rows)
            assertTrue(LibraryLyricsPlan.canApply(loaded.rows[0],a))
            assertFalse(LibraryLyricsPlan.canApply(loaded.rows[0],a.copy(own="changed",effective="changed")))
            assertFalse(CatalogueScanCheckpoint.save(file,listOf(b,a),rows))
            assertEquals(rows,CatalogueScanCheckpoint.load(file)!!.rows)
            assertFalse(CatalogueScanCheckpoint.save(file,List(1001){a},emptyList()))
            assertEquals(rows,CatalogueScanCheckpoint.load(file)!!.rows)
            file.writeText("{broken")
            assertNull(CatalogueScanCheckpoint.load(file))
        }finally{file.delete()}
    }
    @Test fun interruptedWorkerCanPersistItsCompletedRows(){
        val file=File(InstrumentationRegistry.getInstrumentation().targetContext.cacheDir,"catalogue-interrupted-test.json")
        file.delete()
        try {
            val track=LibraryLyricsPlan.Track("a","Song","Artist","a",null,"","")
            val rows=listOf(LibraryLyricsPlan.Result(track,LibraryLyricsPlan.Status.WORDS,"Completed words"))
            val saved=java.util.concurrent.atomic.AtomicBoolean(false)
            val interruptPreserved=java.util.concurrent.atomic.AtomicBoolean(false)
            val worker=Thread {
                Thread.currentThread().interrupt()
                try { throw InterruptedException("cancelled") }
                finally {
                    saved.set(CatalogueScanCheckpoint.save(file,listOf(track),rows))
                    interruptPreserved.set(Thread.currentThread().isInterrupted)
                }
            }
            worker.uncaughtExceptionHandler=Thread.UncaughtExceptionHandler { _, error ->
                if(error !is InterruptedException) throw error
            }
            worker.start();worker.join(10000)
            assertFalse("worker did not finish",worker.isAlive)
            assertTrue("interrupted worker could not persist",saved.get())
            assertTrue("interrupt status was lost",interruptPreserved.get())
            assertEquals(rows,CatalogueScanCheckpoint.load(file)!!.rows)
        }finally{file.delete()}
    }

}
