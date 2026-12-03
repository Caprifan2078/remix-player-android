package app.remix.player

/** Target budgets, not hard process-memory limits. Leave normal audio buffering
 * unchanged on larger heaps; reserve space for UI and two simultaneous players. */
internal object PlaybackMemoryPolicy {
    private const val MIB=1024L*1024
    data class Budget(val primaryBytes:Int?,val secondaryBytes:Int?,val coverBytes:Int,val coverDimension:Int)
    fun forHeap(heap:Long):Budget {
        val safe=heap.coerceAtLeast(8*MIB)
        val cover=(safe/32).coerceIn(MIB/4,8*MIB).toInt()
        if(safe>64*MIB)return Budget(null,null,cover,768)
        return Budget((safe/8).toInt(),(safe/16).toInt(),cover,if(safe<=32*MIB)384 else 512)
    }
}
