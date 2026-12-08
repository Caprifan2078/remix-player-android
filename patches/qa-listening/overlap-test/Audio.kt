package androidx.media3.exoplayer.audio
import android.content.Context
interface AudioSink
class DefaultAudioSink:AudioSink {class Builder(context:Context){fun setEnableFloatOutput(v:Boolean)=this;fun setEnableAudioTrackPlaybackParams(v:Boolean)=this;fun build()=DefaultAudioSink()}}
