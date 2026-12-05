package androidx.media3.common
class MediaItem(val id:String)
interface Player {
    companion object { const val STATE_IDLE=1;const val STATE_BUFFERING=2;const val STATE_READY=3;const val STATE_ENDED=4 }
    val mediaItemCount:Int
    val currentMediaItemIndex:Int
    val nextMediaItemIndex:Int
    val previousMediaItemIndex:Int
    val playbackState:Int
    val playWhenReady:Boolean
    val playerError:Any?
    fun seekToDefaultPosition(index:Int)
    fun seekToNext()
    fun seekToPrevious()
    fun prepare()
    fun play()
    fun pause()
    fun replaceMediaItem(index:Int,item:MediaItem)
    fun seekTo(index:Int,position:Long)
    fun seekTo(position:Long)
}
