package app.remix.player
import android.content.Context
import android.net.Uri
object WaveReader {
    var reads=0
    var onRead:(()->Unit)?=null
    var emitPreview=false
    var incomplete=false
    var fail=false
    fun read(c:Context,u:Uri,onPreview:((FloatArray,Int)->Unit)?=null):FloatArray?{
        reads++;val value=FloatArray(160){(c.contentResolver.modified.coerceIn(1,9)/10f)}
        if(emitPreview)onPreview?.invoke(value,160)
        onRead?.invoke()
        if(fail)throw IllegalStateException("decoder fixture")
        return if(incomplete)null else value
    }
}
