package android.content
import android.net.Uri
import java.io.File
class Context(val cacheDir:File,val contentResolver:Resolver)
class Resolver(var size:Long=1234,var modified:Long=1){
    var reads=0
    var onQuery:(()->Unit)?=null
    fun query(u:Uri,columns:Array<String>,a:Any?,b:Any?,c:Any?):Cursor?{
        reads++;val snapshot=Cursor(size,modified);onQuery?.invoke();return snapshot
    }
}
class Cursor(private val size:Long,private val modified:Long):AutoCloseable{
    fun moveToFirst()=true
    fun isNull(i:Int)=false
    fun getLong(i:Int)=if(i==0)size else modified
    override fun close(){}
}
