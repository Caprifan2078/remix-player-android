package app.remix.player

import java.util.Locale

/** Immutable membership/order snapshot. Metadata is immutable in Track; rebuilding the
 * library index invalidates this snapshot. Filter after stable sorting so repeated
 * queries don't normalize keys or sort the entire collection again. */
internal class LibraryOrderIndex<T>(items:List<T>,title:(T)->String,artist:(T)->String){
    private val source=items.toList()
    private data class Row<T>(val item:T,val title:String,val artist:String)
    private val rows by lazy(LazyThreadSafetyMode.NONE){source.map{Row(it,title(it).lowercase(Locale.ROOT),artist(it).lowercase(Locale.ROOT))}}
    private val orders=HashMap<Int,List<T>>(3)
    fun ordered(mode:Int):List<T> = when(mode){
        1,2,4->orders.getOrPut(mode){
            val comparator=when(mode){
                1->compareBy<Row<T>>{it.title}.thenBy{it.artist}
                2->compareBy<Row<T>>{it.artist}.thenBy{it.title}
                else->compareByDescending<Row<T>>{it.title}.thenBy{it.artist}
            }
            rows.sortedWith(comparator).map{it.item}
        }
        3->source.asReversed()
        else->source
    }
}

/** One-entry cache: current song metadata is read every playback tick. Exact
 * inputs are the key, so edits or a switch to another remix invalidate it. */
internal class CurrentMetadataCache<T:Any>(private val clean:(String,String)->T){
    private data class Entry<T>(val title:String,val artist:String,val value:T)
    private var entry:Entry<T>?=null
    fun get(title:String,artist:String):T{
        entry?.let{if(it.title==title&&it.artist==artist)return it.value}
        return clean(title,artist).also{entry=Entry(title,artist,it)}
    }
}
