#!/usr/bin/env python3
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';base=Path(__file__).parent
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:120],s.count(a));p.write_text(s.replace(a,b))
for name in ['ReplayGainCore.kt','ReplayGainSink.kt']:shutil.copyfile(base/name,src/name)
p=src/'PlaybackService.kt'
edit(p,'        super.onCreate();PlaybackOptions.fadeMs=','        super.onCreate();ReplayGainSettings.mode=ReplayGainCore.mode(getSharedPreferences("play_options",MODE_PRIVATE).getString("replay_gain",null));PlaybackOptions.fadeMs=')
edit(p,'override fun buildAudioSink(context: Context, enableFloatOutput: Boolean, enableAudioTrackPlaybackParams: Boolean): AudioSink = DefaultAudioSink.Builder(context)','override fun buildAudioSink(context: Context, enableFloatOutput: Boolean, enableAudioTrackPlaybackParams: Boolean): AudioSink = ReplayGainSink(DefaultAudioSink.Builder(context)')
edit(p,'.setMinPcmBufferDurationUs(200_000).setMaxPcmBufferDurationUs(500_000).build()).build()','.setMinPcmBufferDurationUs(200_000).setMaxPcmBufferDurationUs(500_000).build()).build())')
p=src/'LiveOverlap.kt'
edit(p,'try{val p=ExoPlayer.Builder(context).setLoadControl(playbackLoadControl(true)).build();preview=p;', '''try{val renderers=object:androidx.media3.exoplayer.DefaultRenderersFactory(context){
                    override fun buildAudioSink(context:Context,enableFloatOutput:Boolean,enableAudioTrackPlaybackParams:Boolean):androidx.media3.exoplayer.audio.AudioSink = ReplayGainSink(androidx.media3.exoplayer.audio.DefaultAudioSink.Builder(context).setEnableFloatOutput(enableFloatOutput).setEnableAudioTrackPlaybackParams(enableAudioTrackPlaybackParams).build())
                };val p=ExoPlayer.Builder(context,renderers).setLoadControl(playbackLoadControl(true)).build();preview=p;''')
p=src/'MainActivity.kt'
edit(p,'            "Плавное затухание и Crossfade" to {liveTransitionMenu()},','''            "Плавное затухание и Crossfade" to {liveTransitionMenu()},
            "ReplayGain · "+ReplayGainCore.mode(getSharedPreferences("play_options",MODE_PRIVATE).getString("replay_gain",null)).label to {replayGainMenu()},''')
edit(p,'    private fun liveTransitionMenu(){','''    private fun replayGainMenu(){
        val prefs=getSharedPreferences("play_options",MODE_PRIVATE)
        val current=ReplayGainCore.mode(prefs.getString("replay_gain",null))
        sheet("ReplayGain","Использует существующие метки громкости файла. Без меток звук не меняется. Режим альбома сохраняет относительную громкость песен. Работает для поддерживаемого декодированного PCM в основном плеере и Crossfade; микшер и экспорт не изменяются. Защита по пикам отсчётов, не true peak.",ReplayGainCore.Mode.entries.map{mode->
            ((if(current==mode)"✓ " else "")+mode.label) to {ReplayGainSettings.mode=mode;prefs.edit().putString("replay_gain",mode.name).apply();toast("ReplayGain: "+mode.label)}
        })
    }
    private fun liveTransitionMenu(){''')
shutil.copyfile(base/'ReplayGainInstrumentedTest.kt',root/'app/src/androidTest/java/app/remix/player/ReplayGainInstrumentedTest.kt')
