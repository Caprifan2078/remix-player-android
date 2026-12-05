package android.util
class LruCache<K,V>(private val limit:Int){
    private val data=linkedMapOf<K,V>()
    fun get(key:K):V?=data[key]
    fun put(key:K,value:V){data[key]=value;if(data.size>limit)data.remove(data.keys.first())}
}
