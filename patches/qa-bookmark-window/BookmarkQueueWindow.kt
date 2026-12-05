package app.remix.player

/** Main-thread cache of a bounded immutable timeline window. Never omit the active item. */
internal class BookmarkQueueWindow {
    data class SavedWindow(val ids:List<String>,val index:Int)
    private var owner:Any?=null
    private var count=0
    private var start=-1
    private var ids:List<String> = emptyList()
    fun clear(){owner=null;count=0;start=-1;ids=emptyList()}
    fun capture(timeline:Any,size:Int,selected:Int,read:(Int)->String):SavedWindow?{
        if(size<=0||selected !in 0 until size){clear();return null}
        val limit=QueueSnapshot.LIMIT
        val first=(selected-limit/4).coerceIn(0,(size-limit).coerceAtLeast(0))
        if(owner!==timeline||count!=size||start!=first){
            val next=List(minOf(size,limit)){read(first+it)}
            owner=timeline;count=size;start=first;ids=next
        }
        return SavedWindow(ids,selected-first)
    }
}
