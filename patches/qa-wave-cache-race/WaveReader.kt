package app.remix.player
import android.content.Context
import android.net.Uri
object WaveReader {
    var reads=0
    var onRead:(()->Unit)?=null
    fun read(c:Context,u:Uri,onPreview:((FloatArray,Int)->Unit)?=null):FloatArray?{
        reads++;val value=FloatArray(160){(c.contentResolver.modified.coerceIn(1,9)/10f)}
        onRead?.invoke();return value
    }
}
