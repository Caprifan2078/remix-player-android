package androidx.media3.common
import android.net.Uri
object C {const val INDEX_UNSET=-1;const val USAGE_MEDIA=1;const val AUDIO_CONTENT_TYPE_MUSIC=2}
class AudioAttributes {class Builder{fun setUsage(v:Int)=this;fun setContentType(v:Int)=this;fun build()=AudioAttributes()}}
class Timeline
data class PlaybackParameters(val speed:Float,val pitch:Float=1f){companion object{val DEFAULT=PlaybackParameters(1f)}}
class MediaItem(val mediaId:String,val localConfiguration:LocalConfiguration?=LocalConfiguration(Uri("content")),val requestMetadata:RequestMetadata=RequestMetadata(null)) {
    class LocalConfiguration(val uri:Uri)
    class RequestMetadata(val mediaUri:Uri?)
    companion object {fun fromUri(uri:Uri)=MediaItem("preview",LocalConfiguration(uri))}
}
interface Player {
    class PositionInfo(val mediaItemIndex:Int,val positionMs:Long,val mediaItem:MediaItem?)
    interface Listener {
        fun onPositionDiscontinuity(oldPosition:PositionInfo,newPosition:PositionInfo,reason:Int){}
        fun onTimelineChanged(timeline:Timeline,reason:Int){}
        fun onPlayWhenReadyChanged(playWhenReady:Boolean,reason:Int){}
    }
    companion object {const val STATE_READY=3;const val STATE_BUFFERING=2;const val STATE_IDLE=1;const val STATE_ENDED=4;const val DISCONTINUITY_REASON_SEEK=1;const val DISCONTINUITY_REASON_AUTO_TRANSITION=0}
}
