#!/usr/bin/env python3
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);base=Path(__file__).parent
src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b,count=1):
    s=p.read_text();assert s.count(a)==count,(p,a[:100],s.count(a));p.write_text(s.replace(a,b))
shutil.copyfile(base/'PlaybackRecovery.kt',src/'PlaybackRecovery.kt')
p=src/'MainActivity.kt'
edit(p,'controller?.seekToPrevious()','controller?.let{PlaybackRecovery.adjacent(it,false)}',2)
edit(p,'controller?.seekToNext()','controller?.let{PlaybackRecovery.adjacent(it,true)}',2)
edit(p,'p.seekToPreviousMediaItem();dialog.dismiss()','WidgetPolicy.runIfAllowed(expected,p.currentMediaItem?.mediaId,MixerSession.active){PlaybackRecovery.adjacent(p,false,true)};dialog.dismiss()')
edit(p,'p.seekToNextMediaItem();dialog.dismiss()','WidgetPolicy.runIfAllowed(expected,p.currentMediaItem?.mediaId,MixerSession.active){PlaybackRecovery.adjacent(p,true,true)};dialog.dismiss()')
edit(p,'{player.seekToDefaultPosition(index)}','{PlaybackRecovery.select(player,index)}')
edit(p,'stopPreview();p.seekToDefaultPosition(i);p.play()','stopPreview();PlaybackRecovery.select(p,i,true)')
edit(p,'val play=btn(if(p.playWhenReady)"Пауза" else "Играть"){if(p.playWhenReady)p.pause()else p.play()}','val play=btn(if(PlaybackRecovery.showsPause(p))"Пауза" else "Играть"){if(!WidgetPolicy.runIfAllowed(expected,p.currentMediaItem?.mediaId,MixerSession.active){PlaybackRecovery.toggle(p)})dialog.dismiss()}')
edit(p,'play.text=if(p.playWhenReady)"Пауза" else "Играть"','play.text=if(PlaybackRecovery.showsPause(p))"Пауза" else "Играть"')
edit(p,'toast("Ошибка воспроизведения: ${error.errorCodeName}")','toast(PlaybackRecovery.errorText(error.errorCode))')
edit(p,'if(screen=="Плеер")nowEffectLabel?.let{setTextChanged(it,Presets.active.name)}','if(screen=="Плеер")nowEffectLabel?.let{setTextChanged(it,controller?.playerError?.let{error->PlaybackRecovery.errorText(error.errorCode)}?:Presets.active.name)}')
edit(p,'val artist=listOf(meta?.artist.orEmpty(),if(t!=null&&Presets.active!=Presets.all.first())Presets.active.name else "").filter{it.isNotBlank()}.joinToString(" · ")','val artist=controller?.playerError?.takeUnless{MixerSession.active}?.let{PlaybackRecovery.errorText(it.errorCode)}?:listOf(meta?.artist.orEmpty(),if(t!=null&&Presets.active!=Presets.all.first())Presets.active.name else "").filter{it.isNotBlank()}.joinToString(" · ")')
p=src/'PulseWidget.kt'
edit(p,'    override fun onReceive(context:Context,intent:Intent){','    @androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)\n    override fun onReceive(context:Context,intent:Intent){')
edit(p,'"prev"->if(p.hasPreviousMediaItem())p.seekToPreviousMediaItem()','"prev"->PlaybackRecovery.adjacent(p,false,true)')
edit(p,'"next"->if(p.hasNextMediaItem())p.seekToNextMediaItem()','"next"->PlaybackRecovery.adjacent(p,true,true)')
edit(p,'''                "play"->if(p.mediaItemCount>0){
                    if(p.playWhenReady&&p.playbackState!=Player.STATE_ENDED&&p.playerError==null)p.pause()
                    else{if(p.playbackState==Player.STATE_ENDED)p.seekTo(0);if(p.playbackState==Player.STATE_IDLE)p.prepare();p.play()}
                }''','''                "play"->PlaybackRecovery.toggle(p)''')
p=root/'app/src/androidTest/java/app/remix/player/PlaybackInstrumentedTest.kt'
edit(p,'    @Test fun localPlaybackSeekQueueAndPause(){', '''    @Test fun explicitNavigationRecoversAfterMalformedLocalFile(){
        val c=inst.targetContext;val dir=File(c.filesDir,"mixes").apply{mkdirs()}
        val bad=File.createTempFile("qa-malformed-",".wav",dir);val good=File.createTempFile("qa-valid-",".wav",dir)
        var future:com.google.common.util.concurrent.ListenableFuture<MediaController>?=null
        var controller:MediaController?=null;val previousOverlap=PlaybackOptions.overlapMs;val previousFade=PlaybackOptions.fadeMs
        try{
            bad.writeBytes(ByteArray(4096){0x41})
            good.outputStream().buffered().use{out->StemCore.header(out,44100L*6);repeat(44100*6){i->val sample=(sin(2*Math.PI*i*440/44100)*3000).toInt().toShort();StemCore.writeShort(out,sample);StemCore.writeShort(out,sample)}}
            fun item(f:File):MediaItem{val uri=FileProvider.getUriForFile(c,"app.remix.player.files",f);return MediaItem.Builder().setMediaId(uri.toString()).setUri(uri).setRequestMetadata(MediaItem.RequestMetadata.Builder().setMediaUri(uri).build()).build()}
            val a=item(bad);val b=item(good)
            main{future=MediaController.Builder(c,SessionToken(c,ComponentName(c,PlaybackService::class.java))).buildAsync()}
            val p=future!!.get(15,TimeUnit.SECONDS);controller=p
            main{PlaybackOptions.overlapMs=0;PlaybackOptions.fadeMs=0;p.pause();p.shuffleModeEnabled=false;p.repeatMode=Player.REPEAT_MODE_OFF;p.setMediaItems(listOf(a,b),0,0);p.prepare();p.play()}
            await("Malformed source did not fail"){p.playbackState==Player.STATE_IDLE&&p.playerError!=null&&p.currentMediaItem?.mediaId==a.mediaId}
            main{assertTrue(PlaybackRecovery.adjacent(p,true))}
            await("Explicit next did not recover decoder"){p.playerError==null&&p.currentMediaItem?.mediaId==b.mediaId&&p.isPlaying&&p.currentPosition>250}
            main{p.pause();p.setMediaItems(listOf(b,a),1,0);p.prepare()}
            await("Paused malformed source did not fail"){p.playbackState==Player.STATE_IDLE&&p.playerError!=null}
            main{assertTrue(PlaybackRecovery.adjacent(p,false,true))}
            await("Explicit previous failed to prepare paused track"){p.playerError==null&&p.currentMediaItem?.mediaId==b.mediaId&&p.playbackState==Player.STATE_READY&&!p.playWhenReady&&!p.isPlaying}
            main{PlaybackRecovery.toggle(p)}
            await("Recovered paused track cannot play"){p.isPlaying&&p.currentPosition>250}
        }finally{main{controller?.let{it.pause();it.clearMediaItems()};future?.let{MediaController.releaseFuture(it)};PlaybackOptions.overlapMs=previousOverlap;PlaybackOptions.fadeMs=previousFade};bad.delete();good.delete()}
    }
    @Test fun localPlaybackSeekQueueAndPause(){''')
print('PASS: navigation and widget recovery applied; real malformed/valid WAV regression registered')

# Keep queue and play intent; avoid playing a replacement before its mapped seek.
p=src/'MainActivity.kt'
edit(p,'''            val i=p.currentMediaItemIndex;val playing=p.playWhenReady
            p.replaceMediaItem(i,item(to));p.seekTo(i,target);p.prepare();p.playWhenReady=playing;render()''','''            val i=p.currentMediaItemIndex
            if(!PlaybackRecovery.replaceVersion(p,i,item(to),target)){toast("Песня уже изменилась");return}
            render()''')
p=root/'app/src/androidTest/java/app/remix/player/PlaybackInstrumentedTest.kt'
edit(p,'''            // Enable real two-source transition; primary queue should resume the incoming song beyond its intro.''','''            // Exercise the same replacement helper used by switching versions.
            main{p.pause();p.shuffleModeEnabled=false;p.repeatMode=Player.REPEAT_MODE_OFF;p.setMediaItems(items,0,5000);p.prepare()}
            await("Paused source not ready"){p.playbackState==Player.STATE_READY&&!p.playWhenReady}
            main{assertTrue(PlaybackRecovery.replaceVersion(p,0,items[1],4200))}
            await("Paused replacement lost position or queue"){p.playbackState==Player.STATE_READY&&!p.playWhenReady&&p.currentMediaItem?.mediaId==items[1].mediaId&&p.mediaItemCount==2&&p.currentPosition in 4100L..4300L}
            main{p.play()}
            await("Replacement failed to play"){p.isPlaying&&p.currentPosition>4400}
            main{assertTrue(PlaybackRecovery.replaceVersion(p,0,items[0],5500))}
            await("Playing replacement lost position or intent"){p.isPlaying&&p.currentMediaItem?.mediaId==items[0].mediaId&&p.mediaItemCount==2&&p.currentPosition in 5500L..7000L}
            // Enable real two-source transition; primary queue should resume the incoming song beyond its intro.''')
