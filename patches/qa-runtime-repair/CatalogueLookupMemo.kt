package app.remix.player

/** Per-scan cache only: each track is still independently validated before saving. */
internal class CatalogueLookupMemo<T>(private val reusable:(T)->Boolean,private val weight:(T)->Long,
    private val requestIdentity:(String,String)->Pair<String,String> = {title,artist->title to artist}) {
    private data class Key(val title:String,val artist:String,val seconds:Long)
    private data class Item<T>(val value:T,val weight:Long)
    private val entries=LinkedHashMap<Key,Item<T>>(128,.75f,true)
    private var total=0L
    fun getOrLoad(title:String,artist:String,seconds:Long,load:()->T):T {
        if(Thread.currentThread().isInterrupted)throw InterruptedException()
        val identity=requestIdentity(title,artist)
        val key=Key(identity.first,identity.second,seconds)
        entries[key]?.let{return it.value}
        val value=load()
        if(Thread.currentThread().isInterrupted)throw InterruptedException()
        if(reusable(value)){
            val cost=weight(value)
            if(cost in 0..2_000_000L){
                entries[key]=Item(value,cost);total+=cost
                while(entries.size>128||total>2_000_000L){
                    val iter=entries.entries.iterator();total-=iter.next().value.weight;iter.remove()
                }
            }
        }
        return value
    }
}
