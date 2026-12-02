package app.remix.player

import java.nio.file.Files
fun main(){
    val root=Files.createTempDirectory("remix-footprint-test").toFile()
    val outside=Files.createTempDirectory("remix-outside-test").toFile()
    try{
        check(StorageFootprint.scan(root.resolve("missing"))==StorageFootprint.Result(0,0,true))
        val nested=root.resolve("nested").apply{mkdirs()}
        repeat(1000){i->nested.resolve("f$i").writeBytes(ByteArray(i%100))}
        outside.resolve("not-cache").writeBytes(ByteArray(4096))
        Files.createSymbolicLink(root.resolve("external").toPath(),outside.toPath())
        Files.createSymbolicLink(nested.resolve("cycle").toPath(),root.toPath())
        val found=StorageFootprint.scan(root)
        check(found==StorageFootprint.Result(49500,1000,true))
        val partial=StorageFootprint.scan(root,10);check(!partial.complete&&partial.files<1000&&partial.bytes<=found.bytes)
        try{Thread.currentThread().interrupt();check(runCatching{StorageFootprint.scan(root)}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
        repeat(20){check(StorageFootprint.scan(root)==found)}
        println("PASS: 1000 actual files, bounded partial scan, symbolic link cycle, external link, cancellation and repeated totals")
    }finally{root.resolve("external").delete();root.resolve("nested/cycle").delete();root.deleteRecursively();outside.deleteRecursively()}
}
