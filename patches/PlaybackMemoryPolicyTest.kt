package app.remix.player

fun main(){
    val mib=1024L*1024
    val low=PlaybackMemoryPolicy.forHeap(16*mib)
    check(low.primaryBytes==2*mib.toInt()&&low.secondaryBytes==mib.toInt())
    check(low.coverBytes==mib.toInt()/2&&low.coverDimension==256)
    val normal=PlaybackMemoryPolicy.forHeap(256*mib)
    check(normal.primaryBytes==null&&normal.secondaryBytes==null&&normal.coverBytes==8*mib.toInt()&&normal.coverDimension==768)
    for(i in 0..65536){
        val heap=i*16384L
        val b=PlaybackMemoryPolicy.forHeap(heap)
        check(b.coverBytes in 262144..8388608)
        check(b.coverDimension*b.coverDimension*4<=b.coverBytes)
        if(heap in 8*mib..64*mib){
            check(b.primaryBytes!=null&&b.secondaryBytes!=null)
            check(b.primaryBytes.toLong()+b.secondaryBytes+b.coverBytes<=heap/4)
            check(b.coverDimension in 256..512)
        }else if(heap>64*mib)check(b.primaryBytes==null&&b.secondaryBytes==null)
    }
    check(PlaybackMemoryPolicy.forHeap(Long.MIN_VALUE)==PlaybackMemoryPolicy.forHeap(0))
    check(PlaybackMemoryPolicy.forHeap(Long.MAX_VALUE)==normal)
    // Allocate the three explicit budget amounts in a 16 MiB JVM; this is a
    // budget sanity check, not an Android player or native memory measurement.
    val buffers=listOf(ByteArray(low.primaryBytes!!),ByteArray(low.secondaryBytes!!),ByteArray(low.coverBytes))
    check(buffers.sumOf{it.size}==3670016)
    println("PASS: 65537 heap sizes, 16 MiB policy and allocation sanity, normal defaults")
}
