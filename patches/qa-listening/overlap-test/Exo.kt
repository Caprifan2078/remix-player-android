package androidx.media3.exoplayer
import android.content.Context
import androidx.media3.common.*
import androidx.media3.exoplayer.audio.*
open class DefaultRenderersFactory(context:Context){open fun buildAudioSink(context:Context,enableFloatOutput:Boolean,enableAudioTrackPlaybackParams:Boolean):AudioSink=DefaultAudioSink()}
class ExoPlayer {
    class Builder(context:Context,renderers:DefaultRenderersFactory){fun setLoadControl(control:Any)=this;fun build()=ExoPlayer().also{lastBuilt=it}}
    companion object {var lastBuilt:ExoPlayer?=null}
    private val listeners=mutableListOf<Player.Listener>()
    var items=listOf<MediaItem>();var currentMediaItemIndex=0
    val currentMediaItem get()=items.getOrNull(currentMediaItemIndex)
    val mediaItemCount get()=items.size
    val nextMediaItemIndex get()=if(currentMediaItemIndex+1<items.size)currentMediaItemIndex+1 else C.INDEX_UNSET
    var currentPosition=0L;var duration=20000L;var playbackState=Player.STATE_READY;var playerError:Throwable?=null
    var volume=1f;var playWhenReady=true;var isPlaying=true;var released=false;var seekBuffers=false
    var playbackParameters=PlaybackParameters.DEFAULT
    val seeks=mutableListOf<Pair<Int,Long>>()
    fun getMediaItemAt(i:Int)=items[i]
    fun addListener(l:Player.Listener){listeners.add(l)}
    fun removeListener(l:Player.Listener){listeners.remove(l)}
    fun setAudioAttributes(a:AudioAttributes,focus:Boolean){}
    fun setMediaItem(item:MediaItem){items=listOf(item);currentMediaItemIndex=0;currentPosition=0;isPlaying=false;playWhenReady=false}
    fun prepare(){playbackState=Player.STATE_READY}
    fun play(){playWhenReady=true;isPlaying=true}
    fun release(){released=true;isPlaying=false;playWhenReady=false}
    fun seekTo(i:Int,ms:Long){
        val old=Player.PositionInfo(currentMediaItemIndex,currentPosition,currentMediaItem)
        seeks.add(i to ms);currentMediaItemIndex=i;currentPosition=ms
        if(seekBuffers){playbackState=Player.STATE_BUFFERING;isPlaying=false}
        val next=Player.PositionInfo(i,ms,currentMediaItem)
        listeners.toList().forEach{it.onPositionDiscontinuity(old,next,Player.DISCONTINUITY_REASON_SEEK)}
    }
    fun autoTransition(){val old=Player.PositionInfo(currentMediaItemIndex,currentPosition,currentMediaItem);currentMediaItemIndex++;currentPosition=0;val next=Player.PositionInfo(currentMediaItemIndex,0,currentMediaItem);listeners.toList().forEach{it.onPositionDiscontinuity(old,next,Player.DISCONTINUITY_REASON_AUTO_TRANSITION)}}
}
