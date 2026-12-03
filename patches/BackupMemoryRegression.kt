package app.remix.player
import java.io.File
import java.nio.file.Files
import java.util.zip.ZipOutputStream
import java.util.zip.ZipEntry

fun main(){
    val root=Files.createTempDirectory("backup-memory").toFile()
    try{
        fun archive(name:String,size:Int):File = File(root,name).also{file->
            ZipOutputStream(file.outputStream()).use{z->
                fun entry(name:String,bytes:ByteArray){z.putNextEntry(ZipEntry(name));z.write(bytes);z.closeEntry()}
                entry("remix-backup-v1",byteArrayOf(49))
                z.putNextEntry(ZipEntry("library.json"))
                val block=ByteArray(65536){32};var remaining=size
                while(remaining>0){val n=minOf(remaining,block.size);z.write(block,0,n);remaining-=n}
                z.closeEntry()
                entry("audio/0.mp3",byteArrayOf(1,2,3));entry("complete",byteArrayOf(82,80,66,1))
            }
        }
        val huge=archive("large.zip",12*1024*1024);val dir=File(root,"restore-large")
        val failure=runCatching{huge.inputStream().use{BackupCore.read(it,dir)}}.exceptionOrNull()
        check(failure is IllegalArgumentException&&failure.message.orEmpty().contains("Метаданные")){"Expected controlled metadata rejection, got "+failure?.javaClass?.simpleName+": "+failure?.message}
        check(!dir.exists())
        val small=archive("small.zip",512*1024);val valid=File(root,"restore-small")
        val result=small.inputStream().use{BackupCore.read(it,valid)}
        check(result.metadata.size==512*1024&&result.files.single().readBytes().contentEquals(byteArrayOf(1,2,3)))
        println("PASS: oversized compressed metadata rejected, rollback clean, small backup restored")
    }finally{root.deleteRecursively()}
}
