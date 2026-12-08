package app.remix.player
import java.io.*
import java.nio.file.Files
import java.util.zip.*
import kotlin.random.Random

fun main(){
    val root=Files.createTempDirectory("remix-backup-adversarial-").toFile()
    try{
        val random=Random(1743);var recovered=0;var bytes=0L
        repeat(150){i->
            val payload=List(random.nextInt(1,8)){random.nextBytes(random.nextInt(1,8192))}
            val metadata="{\"fixture\":$i,\"note\":\"Проверка 🎵\"}".toByteArray()
            val archive=ByteArrayOutputStream();val progress=mutableListOf<Int>()
            BackupCore.write(archive,metadata,payload.map{p->BackupCore.Item("mp3"){ByteArrayInputStream(p)}},{progress.add(it)})
            check(progress==payload.indices.map{it+1})
            val dir=File(root,"good-$i");val readProgress=mutableListOf<Pair<Int,Int>>()
            val restored=BackupCore.read(ByteArrayInputStream(archive.toByteArray()),dir){a,b->readProgress.add(a to b)}
            check(restored.metadata.contentEquals(metadata));check(restored.files.size==payload.size)
            restored.files.forEachIndexed{j,f->check(f.canonicalFile.parentFile==dir.canonicalFile);check(f.readBytes().contentEquals(payload[j]));recovered++;bytes+=payload[j].size}
            check(readProgress==payload.indices.map{it+1 to payload.size});check(dir.deleteRecursively())
        }
        fun archive(vararg entries:Pair<String,ByteArray>):ByteArray=ByteArrayOutputStream().also{out->ZipOutputStream(out).use{z->for((name,data) in entries){z.putNextEntry(ZipEntry(name));z.write(data);z.closeEntry()}}}.toByteArray()
        val magic="remix-backup-v1" to "1".toByteArray();val meta="library.json" to "{}".toByteArray();val audio="audio/0.mp3" to byteArrayOf(1,2,3,4);val done="complete" to byteArrayOf(82,80,66,1)
        val malformed=listOf(
            archive(magic,meta,"../escape.mp3" to audio.second,done),
            archive(magic,meta,"audio/../escape.mp3" to audio.second,done),
            archive(magic,meta,"/absolute.mp3" to audio.second,done),
            archive(magic,meta,"audio/0.exe" to audio.second,done),
            archive(magic,meta,"audio/1.mp3" to audio.second,done),
            archive(magic,meta,"audio/0.mp3" to byteArrayOf(),done),
            archive(magic,meta,audio),
            archive(magic,meta,audio,"complete" to byteArrayOf(0,0,0,0)),
            archive(magic,meta,audio,done,"extra.txt" to byteArrayOf(9)),
            archive("remix-backup-v1" to "60001".toByteArray(),meta,audio,done),
            archive("remix-backup-v1" to "-1".toByteArray(),meta,audio,done),
            archive(magic,"library.json" to byteArrayOf(),audio,done),
            archive(magic,"other.json" to byteArrayOf(1),audio,done)
        )
        malformed.forEachIndexed{i,data->val dir=File(root,"bad-$i");check(runCatching{BackupCore.read(ByteArrayInputStream(data),dir)}.isFailure){"accepted malformed archive $i"};check(!dir.exists()){ "partial restore survived $i" }}
        val valid=archive(magic,meta,audio,done);val cancelDir=File(root,"cancelled")
        try{Thread.currentThread().interrupt();check(runCatching{BackupCore.read(ByteArrayInputStream(valid),cancelDir)}.isFailure);check(Thread.currentThread().isInterrupted);check(!cancelDir.exists())}finally{Thread.interrupted()}
        check(!File(root,"escape.mp3").exists())
        println("PASS 150 archive round trips, $recovered exact file payloads ($bytes bytes); ${malformed.size} malformed archives rejected with cleanup; cancellation cleanup")
    }finally{root.deleteRecursively()}
}
