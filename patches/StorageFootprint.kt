package app.remix.player

import java.io.File
import java.io.IOException
import java.nio.file.*
import java.nio.file.attribute.BasicFileAttributes

/** Read-only, cancellable scan. Never follows symlinks or claims a partial count is exact. */
internal object StorageFootprint {
    data class Result(val bytes:Long,val files:Int,val complete:Boolean)
    fun scan(root:File,limit:Int=200_000):Result{
        require(limit in 1..1_000_000)
        fun checkCancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException()}
        checkCancelled()
        val path=root.toPath()
        if(Files.notExists(path,LinkOption.NOFOLLOW_LINKS))return Result(0,0,true)
        var bytes=0L;var files=0;var entries=0;var complete=true
        fun visit():FileVisitResult{
            checkCancelled()
            if(++entries>limit){complete=false;return FileVisitResult.TERMINATE}
            return FileVisitResult.CONTINUE
        }
        try{
            Files.walkFileTree(path,object:SimpleFileVisitor<Path>(){
                override fun preVisitDirectory(dir:Path,attrs:BasicFileAttributes)=visit()
                override fun visitFile(file:Path,attrs:BasicFileAttributes):FileVisitResult{
                    val status=visit();if(status!=FileVisitResult.CONTINUE)return status
                    if(attrs.isRegularFile){files++;bytes=Math.addExact(bytes,attrs.size())}
                    return FileVisitResult.CONTINUE
                }
                override fun visitFileFailed(file:Path,exc:IOException):FileVisitResult{complete=false;return visit()}
                override fun postVisitDirectory(dir:Path,exc:IOException?):FileVisitResult{checkCancelled();if(exc!=null)complete=false;return FileVisitResult.CONTINUE}
            })
        }catch(e:IOException){complete=false}catch(e:SecurityException){complete=false}
        checkCancelled()
        return Result(bytes,files,complete)
    }
}
