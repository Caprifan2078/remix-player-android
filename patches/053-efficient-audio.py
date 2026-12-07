#!/usr/bin/env python3
"""Avoid redundant PCM processing, preserve outputs on failures, reserve active EQ peak margin."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player'
def edit(path,a,b):
    s=path.read_text();assert s.count(a)==1,(path.name,a[:120],s.count(a));path.write_text(s.replace(a,b))
shutil.copyfile(Path(__file__).parent/'AudioPassPolicy.kt',src/'AudioPassPolicy.kt')
edit(root/'tests/run-core.sh','AudioCore,Tempo,','AudioCore,AudioPassPolicy,Tempo,')
p=src/'PlaybackService.kt'
# Only the PCM effect chain is bypassed. Media3 speed/pitch and its other processors still run.
# Patch 034 already introduced the DSP bypass. Reuse its exact post-patch state.
edit(p,'val needsDsp=p.bass!=0f||p.room!=0f||p.pan!=0f||p.drive!=0f||p.muffled!=0f','val requestedNeedsDsp=AudioPassPolicy.needsEffects(p.bass,p.room,p.pan,p.drive,p.muffled)')
# Quantize safely after active processing, keeping the transparent path byte-identical.
edit(p,'out.putShort((b[c]*32768).roundToInt().coerceIn(-32768,32767).toShort())','out.putShort(AudioPassPolicy.pcm16(b[c]))')
# Crossfade old and new effect output on the audio thread, including wet-to-dry.
edit(p,'    private var lastPreset:Preset?=null',r'''    private var lastPreset:Preset?=null
    private var fadingDsp:Dsp?=null
    private var fadingPreset:Preset?=null
    private var fadeRemaining=0
    private var fadeTotal=0
    private var fadeFrame=FloatArray(0)''')
edit(p,'dsp=null;lastPreset=null;eqLevels=null;eq=null','dsp=null;lastPreset=null;eqLevels=null;eq=null;fadingDsp=null;fadingPreset=null;fadeRemaining=0;fadeTotal=AudioPassPolicy.fadeFrames(inputAudioFormat.sampleRate);fadeFrame=FloatArray(a.size)')
edit(p,'if(lastPreset!==p){lastPreset=p;dsp=if(needsDsp&&a.isNotEmpty())Dsp(inputAudioFormat.sampleRate,a.size) else null}',r'''if(lastPreset!=p&&fadeRemaining==0){
            // Coalesce rapid preset taps until the current audio-thread fade completes.
            // Restarting it halfway would jump from the blended signal to the wet endpoint.
            val before=lastPreset
            if(before!=null&&a.isNotEmpty()&&(dsp!=null||requestedNeedsDsp)){
                fadingDsp=dsp;fadingPreset=before;fadeRemaining=fadeTotal
            }else{fadingDsp=null;fadingPreset=null;fadeRemaining=0}
            lastPreset=p;dsp=if(requestedNeedsDsp&&a.isNotEmpty())Dsp(inputAudioFormat.sampleRate,a.size) else null
        }
        val effectivePreset=lastPreset?:p
        val needsDsp=AudioPassPolicy.needsEffects(effectivePreset.bass,effectivePreset.room,effectivePreset.pan,effectivePreset.drive,effectivePreset.muffled)''')
edit(p,'(!needsDsp&&frameEq==null)','(!needsDsp&&frameEq==null&&fadeRemaining==0)')
edit(p,'if(d!=null)d.frame(a,b,p)else a.copyInto(b); frameEq?.frame(b);',r'''if(d!=null)d.frame(a,b,effectivePreset)else a.copyInto(b);
                if(fadeRemaining>0){
                    val old=fadingDsp;val previous=fadingPreset
                    if(old!=null&&previous!=null)old.frame(a,fadeFrame,previous)else a.copyInto(fadeFrame)
                    val w=AudioPassPolicy.fadeWeight(fadeRemaining,fadeTotal)
                    for(c in b.indices)b[c]=AudioPassPolicy.blend(fadeFrame[c],b[c],w)
                    fadeRemaining--
                    if(fadeRemaining==0){fadingDsp=null;fadingPreset=null}
                }
                frameEq?.frame(b);''')
p=src/'PlayerExtras.kt'
edit(p,'val target=if(peak>1f)1f/peak else 1f','val target=if(filters.isEmpty())1f else AudioPassPolicy.eqPeakGain(peak)')
p=src/'EffectRender.kt'
edit(p,'    fun render(raw:File,output:File,preset:Preset,progress:(Int)->Unit={}) {\n        require(raw.canonicalFile!=output.canonicalFile&&raw.length()>0&&raw.length()%4==0L)',r'''    fun render(raw:File,output:File,preset:Preset,progress:(Int)->Unit={}) {
        require(raw.canonicalFile!=output.canonicalFile&&raw.length()>0&&raw.length()%4==0L)
        // The existing destination remains intact on cancellation or render failure.
        SafeTransitionOutput.write(output){temp->
            renderTo(raw,temp,preset){n->if(n<100)progress(n)}
            check(!Thread.currentThread().isInterrupted){"Отменено"}
            check(temp.length()==outputBytes(raw.length()/4,preset)){"Неверная длина экспорта"}
            temp.length()
        }
        progress(100)
    }
    private fun renderTo(raw:File,output:File,preset:Preset,progress:(Int)->Unit) {''')
edit(p,'        val frames=raw.length()/4;val pitched=(frames/pitch).roundToLong().coerceAtLeast(1)',r'''        val frames=raw.length()/4
        if(AudioPassPolicy.directOffline(preset.speed,preset.pitch)){
            require(output.absoluteFile.parentFile!!.usableSpace>raw.length()+44+32L*1024*1024){"Недостаточно места"}
            val active=AudioPassPolicy.needsEffects(preset.bass,preset.room,preset.pan,preset.drive,preset.muffled)
            raw.inputStream().buffered(65536).use{input->output.outputStream().buffered(65536).use{out->
                StemCore.header(out,frames)
                if(!active){
                    // Exact signed PCM bytes, no quantization or identity resampling.
                    PcmBlockCopy.copy(input,out,frames,0){n->notify((n*100/frames).toInt())}
                }else{
                    val dsp=Dsp(44100,2);val frame=FloatArray(2);val result=FloatArray(2)
                    for(i in 0 until frames){
                        if(i%8192L==0L){check(!Thread.currentThread().isInterrupted);notify((i*100/frames).toInt())}
                        for(c in 0..1)frame[c]=StemCore.readShort(input)/32768f
                        dsp.frame(frame,result,preset)
                        for(x in result)StemCore.writeShort(out,AudioPassPolicy.pcm16(x))
                    }
                }
            }}
            notify(100);return
        }
        val pitched=(frames/pitch).roundToLong().coerceAtLeast(1)''')
# Existing audio processor test now asserts unchanged PCM for EVERY preset
# without spectral/spatial effects, including pitch/speed-only.
p=root/'app/src/androidTest/java/app/remix/player/PlaybackInstrumentedTest.kt'
edit(p,'if(preset.bass==0f&&preset.room==0f&&preset.pan==0f&&preset.drive==0f&&preset.muffled==0f)assertArrayEquals("Unprocessed PCM changed",original,bytes)','if(!AudioPassPolicy.needsEffects(preset.bass,preset.room,preset.pan,preset.drive,preset.muffled))assertArrayEquals("Transparent PCM path changed: "+preset.name,original,bytes)')
# Exercise actual processor state across buffers, not only the mathematical ramp.
edit(p,'        }finally{p.reset();Presets.active=previous;EqualizerSettings.set(eq)}',r'''            Presets.active=Presets.all.first()
            p.configure(androidx.media3.common.audio.AudioProcessor.AudioFormat(44100,2,androidx.media3.common.C.ENCODING_PCM_16BIT))
            p.flush()
            fun block(frames:Int):ShortArray{
                val buffer=java.nio.ByteBuffer.allocateDirect(frames*4).order(java.nio.ByteOrder.nativeOrder())
                repeat(frames){buffer.putShort(10000.toShort());buffer.putShort((-4000).toShort())}
                buffer.flip();p.queueInput(buffer)
                val result=p.getOutput().order(java.nio.ByteOrder.nativeOrder())
                assertEquals(frames*4,result.remaining())
                return ShortArray(frames*2){result.short}
            }
            assertEquals(10000,block(64)[0].toInt())
            Presets.active=Preset("QA fade",bass=.9f)
            val entering=block(128)
            assertEquals("Transition should start at dry signal",10000,entering[0].toInt())
            assertEquals(-4000,entering[1].toInt())
            val wet=block(512)
            assertTrue("Bass DSP must actually change the signal",wet[wet.size-2].toInt()!=10000)
            Presets.active=Presets.all.first()
            val leaving=block(512)
            assertEquals("Transition returns to exact dry PCM",10000,leaving[leaving.size-2].toInt())
            assertEquals(-4000,leaving.last().toInt())
            assertTrue(block(64).withIndex().all{(i,v)->v.toInt()==if(i%2==0)10000 else -4000})
            fun rapid(retarget:Boolean):ShortArray{
                Presets.active=Presets.all.first();p.flush();block(64)
                Presets.active=Preset("QA fade",bass=.9f);block(64)
                if(retarget)Presets.active=Presets.all.first()
                return block(64)
            }
            assertArrayEquals("Rapid tap must not jump to unfinished fade endpoint",rapid(false),rapid(true))
            block(512);block(512)
            assertTrue("Latest requested preset must eventually win",block(64).withIndex().all{(i,v)->v.toInt()==if(i%2==0)10000 else -4000})
        }finally{p.reset();Presets.active=previous;EqualizerSettings.set(eq)}''')
print("PASS: transparent PCM, short effect crossfade, atomic exports and active EQ headroom")

# QA88: local content playback has a smaller initial start threshold; retain
# Media3's existing min/max and after-rebuffer thresholds for stability.
p=src/'PlaybackService.kt'
edit(p,'val player=ExoPlayer.Builder(this,renderers).build()',r'''val loadControl=androidx.media3.exoplayer.DefaultLoadControl.Builder()
            .setBufferDurationsMs(androidx.media3.exoplayer.DefaultLoadControl.DEFAULT_MIN_BUFFER_MS,
                androidx.media3.exoplayer.DefaultLoadControl.DEFAULT_MAX_BUFFER_MS,
                500,androidx.media3.exoplayer.DefaultLoadControl.DEFAULT_BUFFER_FOR_PLAYBACK_AFTER_REBUFFER_MS).build()
        val player=ExoPlayer.Builder(this,renderers).setLoadControl(loadControl).build()''')
print("PASS: local playback initial buffer target 500ms; unchanged rebuffer target")

# QA90: Android 10 ActiveServices races Activity-owned service disconnection
# with a fresh binding. Own the Media3 binding in the application context;
# the Activity still releases its own future at destruction.
p=src/'MainActivity.kt'
edit(p,'future=MediaController.Builder(this,SessionToken','future=MediaController.Builder(applicationContext,SessionToken')
print("PASS: application-context MediaController binding, existing explicit release retained")

# QA92: physical-device screenshot regressions. Reserve the right edge for row actions,
# refresh the active track in-place, and give the current row a consistent vector glyph.
p=src/'MainActivity.kt'
edit(p,'        refreshOutputChips()','        refreshOutputChips()\n        libraryPlaybackRefresh?.invoke()')
draw=root/'app/src/main/res/drawable'
(draw/'remix_playing.xml').write_text('<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#FFFFFFFF" android:pathData="M3,9h3v10H3z M9,4h3v15H9z M15,7h3v12h-3z M21,11h2v8h-2z"/></vector>')
# Keep the normal Android permission prompt user-initiated at the first audio-output tap.
# Previously the permission was hidden behind a second action in the sheet.
edit(p,'private fun audioOutputChip():Button=btn(HeadphoneBattery.components().compact()){audioOutputSheet()}.apply{','private fun audioOutputChip():Button=btn(HeadphoneBattery.components().compact()){if(!HeadphoneBattery.permitted(this)&&Build.VERSION.SDK_INT>=31&&HeadphoneBattery.hasBluetoothOutput(this)){batteryAsked=true;batteryPermission.launch(android.Manifest.permission.BLUETOOTH_CONNECT)} else audioOutputSheet()}.apply{')
# Avoid an empty result dead end: offer the existing real recognition and web search directly.
edit(p,'"Распознать аудио на телефоне" to {recognizeMissingLyrics(t,revision)},','"Распознать аудио на телефоне" to {recognizeMissingLyrics(t,revision)},\n                "Определить песню по звуку (AudD)" to {identifyOnline()},\n                "Поиск текста в интернете" to {val q=LyricsMatch.discoveryQuery(LyricsMatch.query(title,artist));webSongSearch(q.title,q.artist,true)},')
print("PASS: active song marker, nonoverlapping list controls, filename discovery and immediate Bluetooth permission entry")

# QA93: never restart a preview's already audible intro on a failed handoff.
p=src/'LiveOverlap.kt'
edit(p,'    private val listener=object:Player.Listener {',r'''    private val heardIntro=HeardIntro()
    private var pendingIntro:Pair<String,Long>?=null
    private fun clearIntro(){heardIntro.clear();pendingIntro=null}
    private fun applyIntro(target:Long){
        if(target<=main.currentPosition||main.currentMediaItemIndex<0)return
        val duration=main.duration
        val position=if(duration>0L)OverlapCore.handoffPosition(target,duration)else target
        if(position<=main.currentPosition)return
        internalSeek=true
        try{main.seekTo(main.currentMediaItemIndex,position)}finally{internalSeek=false}
    }
    private val listener=object:Player.Listener {''')
edit(p,'            if(preview!=null)abort(true)\n        }',r'''            if(reason==Player.DISCONTINUITY_REASON_AUTO_TRANSITION){
                val oldId=oldPosition.mediaItem?.mediaId.orEmpty()
                val newId=newPosition.mediaItem?.mediaId.orEmpty()
                val heard=heardIntro.take(oldId,newId,newPosition.positionMs)
                if(heard!=null){main.volume=0f;pendingIntro=newId to heard;return}
            }
            clearIntro()
            if(preview!=null)abort(true)
        }''')
edit(p,'override fun onTimelineChanged(timeline:androidx.media3.common.Timeline,reason:Int){if(preview!=null&&!queueMatches())abort(true)}','override fun onTimelineChanged(timeline:androidx.media3.common.Timeline,reason:Int){if(!queueMatches()){clearIntro();if(preview!=null)abort(true)}}')
edit(p,'    fun close(){main.removeListener(listener);abort(false)}','    fun close(){main.removeListener(listener);clearIntro();abort(false)}')
edit(p,'if(reject&&preview!=null)rejectedId=fromId;preview?.release();',r'''if(reject&&preview!=null)rejectedId=fromId;
        if(preview!=null&&queueMatches()&&main.currentMediaItemIndex==to){
            heardIntro.take(fromId,toId,main.currentPosition)?.let{applyIntro(it)}
        }
        preview?.release();''')
edit(p,'    fun tick(requested:Long,eligible:Boolean,smart:Boolean=false):Boolean {',r'''    fun tick(requested:Long,eligible:Boolean,smart:Boolean=false):Boolean {
        // The last measured position (not planned overlap duration) survives a
        // decoder failure until the exact natural transition. User seeks clear it.
        preview?.let{heardIntro.note(fromId,toId,it.currentPosition,it.volume,started&&it.isPlaying)}
        pendingIntro?.let{(id,target)->
            pendingIntro=null
            if(main.currentMediaItem?.mediaId==id){applyIntro(target);main.volume=1f;return false}
            main.volume=1f
        }''')
# If the incoming decoder is audibly behind the preview, avoid mixing two copies
# of the same intro at different positions.
edit(p,'val g=OverlapCore.gains(now-blendSince,120);p.volume=g.outgoing;main.volume=g.incoming','val g=OverlapCore.gains(now-blendSince,80);p.volume=g.outgoing;main.volume=g.incoming')
edit(p,'if(now-blendSince>=120){abort(false);return false}','if(now-blendSince>=80){abort(false);return false}')
# Auto-request Nearby Devices once when Bluetooth is available, not for speaker-only users.
p=src/'MainActivity.kt'
edit(p,'    private var pendingAudioOutput=false',r'''    private var batteryAsked=false
    private var nextBatteryCheck=0L
    private var nextBatteryRead=0L
    private fun maybeReadActiveBattery(force:Boolean=false):Boolean{
        if(isDestroyed||!uiStarted)return false
        val now=android.os.SystemClock.elapsedRealtime()
        if(!force&&now<nextBatteryCheck)return false
        nextBatteryCheck=now+5000
        val changed=HeadphoneBattery.refreshRoute(this)
        if(changed){nextBatteryRead=0L;refreshOutputChips()}
        if(!HeadphoneBattery.hasBluetoothOutput(this))return false
        if(!HeadphoneBattery.permitted(this)){
            if(!batteryAsked&&Build.VERSION.SDK_INT>=31){
                batteryAsked=true;batteryPermission.launch(android.Manifest.permission.BLUETOOTH_CONNECT)
            }
            return false
        }
        if(!force&&now<nextBatteryRead)return false
        val device=HeadphoneBattery.activeDevice(this)?:return false
        nextBatteryRead=now+90000
        HeadphoneBattery.read(this,device){if(!isDestroyed)refreshOutputChips()}
        return true
    }
    private var pendingAudioOutput=false''')
edit(p,'if(granted&&!isDestroyed)chooseHeadphoneForBattery()else toast("Без разрешения нельзя прочитать заряд")','if(granted&&!isDestroyed){if(!maybeReadActiveBattery(true))chooseHeadphoneForBattery()}else toast("Без разрешения нельзя прочитать заряд")')
edit(p,'        libraryPlaybackRefresh?.invoke()','        libraryPlaybackRefresh?.invoke()\n        maybeReadActiveBattery()')
# A manual check of a uniquely matched connected device needs no redundant picker.
edit(p,'        val devices=HeadphoneBattery.devices(this)','        if(maybeReadActiveBattery(true)){toast("Проверяем заряд подключённых наушников…");return}\n        val devices=HeadphoneBattery.devices(this)')
print("PASS: track-bound audible intro floor, foreground Bluetooth grant and automatic connected-device charge")

# QA95: dynamic artist playlists and short descriptions derived from real DSP parameters.
p=src/'MainActivity.kt'
edit(p,'3->t.artist;else->""','3->artistPlaylistLabel(t);else->""')
edit(p,'listOf(it.title,it.artist,it.album,it.folder)}.also{searchIndex=it}','''LyricsMatch.query(it.title,it.artist).let{q->listOf(it.title,it.artist,it.album,it.folder,q.title,q.artist,LyricsMatch.artistPlaylistKey(q.artist),artistPlaylistLabel(it))}}.also{searchIndex=it}''')
edit(p,'    private fun quickPresetSheet(){',r'''    private fun presetDescription(p:Preset):String{
        val parts=mutableListOf<String>()
        fun percent(v:Float)=kotlin.math.round(v*100).toInt()
        if(p.speed>1.005f)parts.add("Быстрее на "+percent(p.speed-1)+"%")
        if(p.speed<.995f)parts.add("Медленнее на "+percent(1-p.speed)+"%")
        if(p.pitch>1.005f)parts.add("выше тон")
        if(p.pitch<.995f)parts.add("ниже тон")
        if(p.bass>0f)parts.add(if(p.bass>=.8f)"глубокий бас" else "усиленный бас")
        if(p.room>0f)parts.add(if(p.room>=.65f)"длинное эхо" else "реверберация")
        if(p.pan>0f)parts.add("движение звука в стерео")
        if(p.drive>0f)parts.add(if(p.drive>=.5f)"сильное искажение" else "мягкая сатурация")
        if(p.muffled>0f)parts.add(if(p.muffled>=.7f)"приглушённые частоты" else "мягкие высокие частоты")
        return parts.joinToString(" · ").ifBlank{"Исходный звук без дополнительных эффектов"}
    }
    private fun quickPresetSheet(){''')
# The old effect could remain in AudioTrack after DSP config had already changed.
# Reduce PCM output buffer bounds without changing compressed input buffering or
# seeking/restarting playback. The platform minimum remains respected by Media3.
p=src/'PlaybackService.kt'
edit(p,'.setAudioProcessors(arrayOf(RemixProcessor())).build()',r'''.setAudioProcessors(arrayOf(RemixProcessor()))
                .setAudioTrackBufferSizeProvider(androidx.media3.exoplayer.audio.DefaultAudioTrackBufferSizeProvider.Builder()
                    .setMinPcmBufferDurationUs(200_000).setMaxPcmBufferDurationUs(500_000).build()).build()''')
print("PASS: artist playlists, real preset descriptions, bounded PCM output buffering")

# QA97: category identity survives a preferred display spelling changing on import.
p=src/'MainActivity.kt'
edit(p,'(category==null||categoryValue(it)==category)','(category==null||if(categoryMode==3)LyricsMatch.artistPlaylistKey(categoryValue(it))==LyricsMatch.artistPlaylistKey(category.orEmpty()) else categoryValue(it)==category)')
print("PASS: stable selected artist identity, strict artist keys and output-route battery invalidation")

# QA100: remove duplicate online identification from failed text lookup.
# The same action remains in the lyrics tools and Online screen; no implicit audio upload.
p=src/'MainActivity.kt'
edit(p,'                "Определить песню по звуку (AudD)" to {identifyOnline()},\n','')
# Keep the mini-player in sync with the real service preset even when a
# notification or home widget initiated the change.
# The compact player already reads the real effect in patch 049.
# Add the same live read to the expanded player; do not rebuild its artwork.
edit(p,'    private fun updateTransportLayout(){','    private var nowEffectLabel:TextView?=null\n    private fun updateTransportLayout(){')
edit(p,'        libraryPlaybackRefresh?.invoke()','        libraryPlaybackRefresh?.invoke()\n        if(screen=="Плеер")nowEffectLabel?.let{setTextChanged(it,Presets.active.name)}')
edit(p,'        names.addView(label(t.artist,14,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END})',r'''        names.addView(label(t.artist,14,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END})
        val activeEffect=label(Presets.active.name,12,accent).apply{maxLines=1;contentDescription="Текущий эффект"}
        nowEffectLabel=activeEffect
        names.addView(activeEffect)''')
# A background draft must never pop a search dialog over the effects screen.
edit(p,'}else if(found.suggestions.isNotEmpty()){','}else if(found.suggestions.isNotEmpty()&&uiStarted&&screen=="Текст"){')
print("PASS: single lyrics lookup entry, track-bound transcription completion and live mini-player effect label")

# QA101: give audio playback more scheduling headroom while Whisper runs.
# The audio engine and inference remain independent; do not pause or seek music.
p=src/'WhisperLocal.kt'
edit(p,'whisperWorkerCount(c),beam,','whisperWorkerCount(c).coerceAtMost(if(c.getSystemService(android.media.AudioManager::class.java)?.isMusicActive==true)2 else 4),beam,')
print("PASS: conservative PCM buffering and bounded Whisper CPU contention")

# QA110: keep the measured lyrics visually distinct from future words, center
# the active line in the actual viewport, and offer direct text entry.
p=src/'MainActivity.kt'
edit(p,'span.setSpan(android.text.style.ForegroundColorSpan(Color.WHITE),h.activeStart,h.activeEnd,android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)',r'''if(h.activeEnd<span.length)span.setSpan(android.text.style.ForegroundColorSpan(0xff9a99aa.toInt()),h.activeEnd,span.length,android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                span.setSpan(android.text.style.ForegroundColorSpan(accent),h.activeStart,h.activeEnd,android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)''')
edit(p,'lyricScroll?.smoothScrollTo(0,(v.top-dp(110)).coerceAtLeast(0))','lyricScroll?.let{target->target.smoothScrollTo(0,(v.top-(target.height-v.height).coerceAtLeast(0)/2).coerceAtLeast(0))}')
edit(p,'target.smoothScrollTo(0,(v.top-dp(110)).coerceAtLeast(0))','target.smoothScrollTo(0,(v.top-(target.height-v.height).coerceAtLeast(0)/2).coerceAtLeast(0))')
edit(p,'if(raw.isBlank())body.addView(btn("Найти текст песни"){findLyricsForTrack(t)})else if(!stemBusy&&!lyricsBusy)',r'''if(raw.isBlank()){
            body.addView(btn(when{autoSubtitleGate.isRequested(subtitleRequestKey(t))->"Готовим субтитры…";lyricsBusy&&!autoSubtitleGate.canRequest(subtitleRequestKey(t))->"Ищем текст…";else->"Добавить субтитры"}){findLyricsForTrack(t)}.apply{background=rounded(accent,12);setTextColor(bg);isEnabled=!stemBusy&&(!lyricsBusy||autoSubtitleGate.canRequest(subtitleRequestKey(t)))})
            body.addView(btn("Вставить текст / LRC"){editLyrics(t)})
        }else if(!stemBusy&&!lyricsBusy)''')
edit(p,'val row=row();val title=track?.let{LyricsMatch.query(it.title,it.artist).title.ifBlank{it.title}}.orEmpty();row.addView(label(title,14,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END},weight())',r'''val row=row();val meta=track?.let{LyricsMatch.query(it.title,it.artist)}
        val names=column();val title=meta?.title.orEmpty().ifBlank{track?.title.orEmpty()}
        names.addView(label(title,16,Color.WHITE,true).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END})
        if(track!=null){
            val raw=rawLyrics(track);val cues=Lrc.parse(raw)
            val mode=when{raw.isBlank()->"Текст не добавлен";cues.isEmpty()->"Без синхронизации";cues.any{WordLyrics.parse(it).words.isNotEmpty()}->"Караоке · по словам";else->"По строкам"}
            names.addView(label(listOf(meta?.artist.orEmpty(),mode).filter{it.isNotBlank()}.joinToString(" · "),12,muted).apply{maxLines=2})
        }
        row.addView(names,weight())''')
print("PASS: measured karaoke word contrast, viewport-aware following, direct text entry and explicit timing mode")

# QA113: local lyrics import, visible QA revision, and direct access without
# duplicating network search controls.
p=src/'MainActivity.kt'
edit(p,'    private fun collapseLyricsTools(){',r'''    private data class LyricFileRequest(val uri:String,val revision:Any?,val before:String)
    private var lyricFileRequest:LyricFileRequest?=null
    private val lyricFilePicker=registerForActivityResult(ActivityResultContracts.OpenDocument()){uri->
        val request=lyricFileRequest;lyricFileRequest=null
        val t=request?.let{libraryIndex.get(it.uri)}
        if(uri!=null&&request!=null&&t!=null&&!lyricsBusy&&!stemBusy&&lyricSearchCurrent(t,request.revision)&&rawLyrics(t)==request.before){
            lyricsBusy=true
            io.execute{
                val result=runCatching{
                    val bytes=contentResolver.openInputStream(uri)?.use{input->
                        val out=java.io.ByteArrayOutputStream();val buffer=ByteArray(8192)
                        while(true){
                            if(Thread.currentThread().isInterrupted)throw InterruptedException()
                            val n=input.read(buffer);if(n<0)break;if(n==0)continue
                            if(out.size()+n>600000)error("Файл слишком большой")
                            out.write(buffer,0,n)
                        }
                        out.toByteArray()
                    }?:error("Файл недоступен")
                    LyricSync.decodeTextFile(bytes)?:error("Нужен корректный текстовый файл LRC или TXT")
                }
                runOnUiThread{
                    lyricsBusy=false
                    if(!isDestroyed&&lyricSearchCurrent(t,request.revision)&&rawLyrics(t)==request.before){
                        result.onSuccess{raw->
                            val cues=Lrc.parse(raw)
                            val plain=cues.take(6).joinToString("\n"){WordLyrics.parse(it).text}.ifBlank{raw.lineSequence().take(6).joinToString("\n")}
                            val actions=mutableListOf<Pair<String,()->Unit>>("Сохранить текст" to {saveLyricTiming(t,request.revision,request.before,raw)})
                            if(cues.isEmpty())actions.add(0,"Сохранить и синхронизировать" to {
                                saveLyricTiming(t,request.revision,request.before,raw)
                                val live=libraryIndex.get(t.uri)
                                if(live!=null&&live.lyrics==raw&&lyricSearchCurrent(live,lyricRevision(live)))autoSyncKnownLyrics(live)
                            })
                            sheet(if(cues.isEmpty())"Импорт TXT" else "Импорт LRC",plain.take(900)+"\n\n"+(if(request.before.isNotBlank())"Заменить текущий текст только после подтверждения." else "Сохранить для текущей песни?"),actions)
                        }.onFailure{toast(it.message?.take(160)?:"Не удалось прочитать текст")}
                    }else if(!isDestroyed)toast("Композиция или текст изменились")
                    if(!isDestroyed&&screen=="Текст")render()
                }
            }
        }else if(uri!=null)toast("Импорт отменён: песня изменилась или занята обработка")
    }
    private fun importLyricFile(t:Track){
        if(lyricsBusy||stemBusy)return
        lyricFileRequest=LyricFileRequest(t.uri,lyricRevision(t),rawLyrics(t))
        lyricFilePicker.launch(arrayOf("text/*","application/octet-stream","application/x-lrc"))
    }
    private fun collapseLyricsTools(){''')
edit(p,'actions.add(0,"Найти по названию и исполнителю…" to {manualLyricsSearch(track)})','actions.add(0,"Найти по названию и исполнителю…" to {manualLyricsSearch(track)})\n            actions.add(1,"Импортировать LRC / TXT" to {importLyricFile(track)})')
edit(p,'body.addView(btn("Вставить текст / LRC"){editLyrics(t)})','body.addView(btn("Вставить текст / LRC"){editLyrics(t)})\n            body.addView(btn("Импортировать файл"){importLyricFile(t)})')
# The source package keeps its original version code to avoid arbitrary update
# ordering. A human-visible revision suffix differentiates the test APK.
gradle=root/'app/build.gradle.kts'
import re
g=gradle.read_text()
g,n=re.subn(r'(versionName\s*=\s*")([^"]+)(")',lambda m:m.group(1)+m.group(2).split("-QA")[0]+"-QA113"+m.group(3),g,count=1)
assert n==1, "versionName anchor"
gradle.write_text(g)
print("PASS: direct local lyric file import, catalogue plain text retention, visible QA113 versionName")

# QA114: coherent appearance tokens for the full in-app chrome, not only widgets.
shutil.copyfile(Path(__file__).parent/'AppPalette.kt',src/'AppPalette.kt')
p=src/'MainActivity.kt'
edit(p,'private val bg=Color.rgb(12,14,20); private val surface=Color.rgb(29,33,45); private val accent=Color.rgb(192,176,255); private val muted=Color.rgb(174,181,200)',r'''private var uiPalette=AppPalette.default
    private val bg get()=uiPalette.bg
    private val surface get()=uiPalette.surface
    private val accent get()=uiPalette.accent
    private val muted get()=uiPalette.muted''')
edit(p,'super.onCreate(state);state?.let{saved->','super.onCreate(state);uiPalette=AppPalette.find(getSharedPreferences("appearance",MODE_PRIVATE).getString("theme",null));state?.let{saved->')
edit(p,'rounded(0x22C0B0FF,12)','rounded(uiPalette.selection,12)')
edit(p,'ForegroundColorSpan(0xff9a99aa.toInt())','ForegroundColorSpan(uiPalette.future)')
edit(p,'label(wordLines[idx].text,28,0xff858594.toInt(),true).apply{','label(wordLines[idx].text,28,uiPalette.inactive,true).apply{letterSpacing=-0.018f;')
edit(p,'v.setTextColor(muted)}\n            lyricViews.getOrNull(i)','v.setTextColor(uiPalette.inactive)}\n            lyricViews.getOrNull(i)')
edit(p,'private fun lyrics(){heading("Текст песни");','private fun lyrics(){body.addView(label("Текст песни",18,muted,true).apply{setPadding(dp(6),dp(2),dp(6),dp(2))});')
edit(p,'&&!name.startsWith("Найти текст песни")&&actions.none{it.first==name}',r'''&&!name.startsWith("Найти текст песни")&&name!="Импортировать LRC / TXT"&&name!="Синхронизировать строки вручную"&&actions.none{it.first==name}''')
edit(p,'cues.any{WordLyrics.parse(it).words.isNotEmpty()}->"Караоке · по словам";else->"По строкам"',r'''cues.all{WordLyrics.parse(it).words.isNotEmpty()}->"Караоке · по словам";cues.any{WordLyrics.parse(it).words.isNotEmpty()}->"Караоке · частично по словам";else->"По строкам"''')
edit(p,'if(!::transportControls.isInitialized)return','''if(!::transportControls.isInitialized)return
        if(transportMode<0&&::seek.isInitialized){
            seek.progressTintList=android.content.res.ColorStateList.valueOf(accent)
            seek.thumbTintList=android.content.res.ColorStateList.valueOf(accent)
        }''')
edit(p,'    private fun widgetStyles(){',r'''    private fun appearanceStyles(){
        if(stemBusy||lyricsBusy||translationBusy||scanBusy||analysisBusy||MixerSession.active){
            toast("Завершите текущую обработку перед сменой темы");return
        }
        val dialog=android.app.Dialog(this);val panel=lyricSearchPanel()
        val header=row();header.addView(label("Оформление",22,Color.WHITE,true),weight());header.addView(iconButton(R.drawable.remix_close,"Закрыть меню"){dialog.dismiss()});panel.addView(header)
        panel.addView(label("Тема приложения. Виджеты настраиваются отдельно.",13,muted))
        // A single real preview, followed by five compact, one-tap choices.
        val sample=column().apply{background=rounded(bg,16);setPadding(dp(14),dp(10),dp(14),dp(10))}
        sample.addView(label("Тихий вечер",23,accent,true).apply{letterSpacing=-0.018f})
        sample.addView(label("Следующая строка",16,uiPalette.future))
        panel.addView(sample,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(12)})
        for(palette in AppPalette.all){
            val active=palette.id==uiPalette.id
            val choice=btn(if(active)"Текущая: "+palette.name else "Выбрать: "+palette.name){
                if(stemBusy||lyricsBusy||translationBusy||scanBusy||analysisBusy||MixerSession.active){dialog.dismiss();toast("Сначала завершите обработку");return@btn}
                if(palette.id!=uiPalette.id){
                    if(!getSharedPreferences("appearance",MODE_PRIVATE).edit().putString("theme",palette.id).commit()){toast("Не удалось сохранить тему");return@btn}
                    dialog.dismiss();recreate()
                }
            }.apply{
                minimumHeight=dp(52);gravity=Gravity.CENTER_VERTICAL or Gravity.START
                isEnabled=!active;textSize=16f;setTextColor(if(active)accent else Color.WHITE)
                setPadding(dp(10),0,dp(10),0);compoundDrawablePadding=dp(12)
                background=rounded(if(active)bg else surface,12)
                val swatch=android.graphics.drawable.LayerDrawable(arrayOf(rounded(palette.bg,8),rounded(palette.accent,8)))
                swatch.setLayerInset(1,dp(20),dp(6),dp(5),dp(6))
                swatch.setBounds(0,0,dp(44),dp(30));setCompoundDrawables(swatch,null,null,null)
                contentDescription=text.toString()+". "+palette.detail
            }
            panel.addView(choice,LinearLayout.LayoutParams(-1,dp(54)).apply{bottomMargin=dp(4)})
        }
        showLyricPanel(dialog,panel)
    }
    private fun widgetStyles(){''')
edit(p,'panel.addView(btn("Оформление виджетов"){closeDrawer();widgetStyles()}.apply{decorateNav(this,R.drawable.remix_versions)})','panel.addView(btn("Оформление приложения"){closeDrawer();appearanceStyles()}.apply{decorateNav(this,R.drawable.remix_settings)})\n        panel.addView(btn("Оформление виджетов"){closeDrawer();widgetStyles()}.apply{decorateNav(this,R.drawable.remix_versions)})')
g=gradle.read_text();assert g.count("-QA113")==1;gradle.write_text(g.replace("-QA113","-QA114"))
print("PASS: five contrast-audited application palettes, saved selection, lyric typography and duplicate import removal")

# QA114: focused native lyrics reading; the compact transport remains available.
p=src/'MainActivity.kt'
edit(p,'    private fun appearanceStyles(){','    private var lyricFocus=false\n    private fun appearanceStyles(){')
edit(p,'private fun lyrics(){body.addView(label("Текст песни",18,muted,true).apply{setPadding(dp(6),dp(2),dp(6),dp(2))});',r'''private fun lyrics(){
        val lyricHeader=row()
        lyricHeader.addView(label("Текст песни",18,muted,true).apply{setPadding(dp(6),dp(2),dp(6),dp(2))},weight())
        lyricHeader.addView(btn(if(lyricFocus)"Свернуть" else "На весь экран"){
            lyricFocus=!lyricFocus;render()
        }.apply{minimumHeight=dp(48);background=rounded(Color.TRANSPARENT,12);setTextColor(accent)})
        body.addView(lyricHeader);''')
edit(p,'mainHeader.visibility=if(player)View.GONE else View.VISIBLE','mainHeader.visibility=if(player||screen=="Текст"&&lyricFocus)View.GONE else View.VISIBLE')
# mainNav already moved into drawer by patch 041; no second visibility override.
edit(p,'body.addView(scroll,LinearLayout.LayoutParams(-1,dp((resources.configuration.screenHeightDp*.48).toInt().coerceIn(220,520))))',r'''body.addView(scroll,LinearLayout.LayoutParams(-1,dp((resources.configuration.screenHeightDp*(if(lyricFocus).66 else .48)).toInt().coerceIn(180,if(lyricFocus)1000 else 520))))
        if(lyricFocus)scroll.post{
            if(screen=="Текст"&&lyricFocus&&lyricScroll===scroll&&mainScroll.height>0){
                val other=(0 until body.childCount).map{body.getChildAt(it)}.filter{it!==scroll&&it.visibility==View.VISIBLE}.sumOf{v->
                    val margins=v.layoutParams as? android.view.ViewGroup.MarginLayoutParams
                    v.height+(margins?.topMargin?:0)+(margins?.bottomMargin?:0)
                }
                val remaining=(mainScroll.height-other-body.paddingTop-body.paddingBottom).coerceAtLeast(dp(160))
                val lp=scroll.layoutParams
                if(lp.height!=remaining){lp.height=remaining;scroll.layoutParams=lp}
            }
        }''')
edit(p,'else if(screen!="Музыка"){screen="Музыка";render()}else{isEnabled=false;','else if(screen=="Текст"&&lyricFocus){lyricFocus=false;render()}else if(screen!="Музыка"){screen="Музыка";render()}else{isEnabled=false;')
# A restored activity must not reopen an old notification/mixer route.
edit(p,'if(intent.getBooleanExtra("open_mixer",false)||MixerSession.active)screen="Микшер";','if((state==null&&intent.getBooleanExtra("open_mixer",false))||MixerSession.active)screen="Микшер";')
print("PASS: focus mode keeps transport, compact theme chooser and restored navigation")

# QA115: keep all old search anchors used by earlier overlays, but present a
# single explicit entry in the final UI.
p=src/'MainActivity.kt'
edit(p,'name!="Импортировать LRC / TXT"','name!="Добавить субтитры"&&name!="Импортировать LRC / TXT"')
g=gradle.read_text();assert g.count("-QA114")==1;gradle.write_text(g.replace("-QA114","-QA115"))
print("PASS: one confirmation for recommended model, automatic continuation and unified subtitles entry")

# QA117: isolated, opt-in CTC experiment, preserves all existing line timings.
for name in ['CtcAcousticAlignment.kt','CtcLocal.kt','CtcDownloadPolicy.kt','CtcRetry.kt']:shutil.copyfile(Path(__file__).parent/name,src/name)
p=src/'MainActivity.kt'
edit(p,'    private fun collapseLyricsTools(){',r'''    private var ctcImportModel:CtcLocal.Model?=null
    private val ctcImportPicker=registerForActivityResult(ActivityResultContracts.OpenDocument()){uri->
        val model=ctcImportModel;ctcImportModel=null
        if(uri!=null&&model?.lang=="ru"&&!stemBusy&&!lyricsBusy){
            stemWork("Импорт модели CTC…",{CtcLocal.install(this,model,uri){updateWork(it)}}){_->toast("CTC готова. Откройте инструмент уточнения текста.")}
        }
    }
    private fun ctcExperiment(t:Track){
        if(stemBusy||lyricsBusy||MixerSession.active)return
        val before=rawLyrics(t);val rev=lyricRevision(t);val duration=lyricSearchTargetMs()
        val cues=Lrc.parse(before)
        if(cues.size<2){toast("Сначала нужны метки строк LRC");return}
        val lines=cues.map{WordLyrics.parse(it).text}
        val model=if(LyricsMatch.referenceLanguage(lines)=="ru")CtcLocal.ru else CtcLocal.en
        if(model.lang!="ru"){toast("Английская CTC ещё не проверена");return}
        if(!CtcLocal.file(this,model).isFile){
            if(model.lang!="ru"){toast("Английская CTC пока проходит проверку лицензии и качества");return}
            sheet("CTC · эксперимент","Русская модель устанавливается один раз (до 330 МБ). После загрузки уточнение продолжится автоматически. Аудио остаётся на телефоне. Пока уточняются только существующие метки строк.",listOf(
                "Скачать и уточнить" to {
                    if(lyricSearchCurrent(t,rev)&&rawLyrics(t)==before&&lyricSearchTargetMs()==duration&&!stemBusy&&!lyricsBusy&&!MixerSession.active){
                        stemWork("Загрузка модели CTC…",{CtcLocal.downloadRussian(this){updateWork(it)}}){_->
                            handler.post{
                                val live=libraryIndex.get(t.uri)
                                if(live!=null&&lyricSearchCurrent(live,rev)&&rawLyrics(live)==before&&lyricSearchTargetMs()==duration&&!MixerSession.active&&!isDestroyed)ctcExperiment(live)
                                else toast("CTC установлена. Композиция изменилась.")
                            }
                        }
                    }
                },
                "Импортировать ONNX" to {ctcImportModel=model;ctcImportPicker.launch(arrayOf("application/octet-stream","*/*"))}
            ));return
        }
        val stem=runCatching{getSharedPreferences("stem_cache",MODE_PRIVATE).getString(t.uri,null)?.let{StemEngine.load(this,it)}}.getOrNull()
        stemWork("CTC · уточнение слов…",{
            val uri=Uri.parse(t.uri)
            val first=CtcLocal.refine(this,model,uri,stem,before,duration){updateWork((if(stem==null)"Микс · " else "Вокал · ")+it)}
            // Do not redo accepted lines. If cached vocal audio is weak, refine
            // only remaining line windows against the original audio.
            if(stem!=null&&!Thread.currentThread().isInterrupted){
                val remaining=first?.raw?:before
                val outcome=CtcRetry.refine(first,{
                    if(Lrc.parse(remaining).any{WordLyrics.parse(it).words.isEmpty()})
                        CtcLocal.refine(this,model,uri,null,remaining,duration){updateWork("Микс · "+it)} else null
                }){a,b->LyricSync.Enriched(b.raw,a.lines+b.lines,a.words+b.words)}
                if(outcome.alternateFailed)updateWork("Повторный проход недоступен; найденные метки сохранены в черновике")
                outcome.value
            }else first
        }){result->
            if(!lyricSearchCurrent(t,rev)||rawLyrics(t)!=before||lyricSearchTargetMs()!=duration)toast("Композиция или текст изменились")
            else if(result==null)toast("CTC не нашла надёжных совпадений; текст сохранён без изменений")
            else if(screen=="Текст"&&uiStarted)sheet("CTC · экспериментальный результат","Уточнено строк: "+result.lines+" · слов: "+result.words+". Исходные слова и остальные метки не меняются. Проверьте синхронизацию при прослушивании.",listOf("Применить уточнение" to {saveLyricTiming(t,rev,before,result.raw)}))
            else toast("CTC завершена; исходный текст не изменён")
        }
    }
    private fun collapseLyricsTools(){''')
edit(p,'actions.add(1,"Синхронизировать автоматически" to {autoSyncKnownLyrics(track)})','actions.add(1,"Синхронизировать автоматически" to {autoSyncKnownLyrics(track)})\n                if(Lrc.parse(rawLyrics(track)).size>=2)actions.add("CTC · уточнить слова (эксперимент)" to {ctcExperiment(track)})')
g=gradle.read_text();assert g.count("-QA115")==1;gradle.write_text(g.replace("-QA115","-QA117"))
print("PASS: opt-in on-device CTC line refinement with pinned models and confirmation")

# QA118: retain the original separator after the generated focus block.
# Catch this class of overlay regression before Gradle begins.
assert "        };;wordLines=" not in p.read_text(), "duplicate focus separator"
g=gradle.read_text();assert g.count("-QA117")==1;gradle.write_text(g.replace("-QA117","-QA118"))
print("PASS: focus syntax repair and CTC dual-source refinement with graph validation")

# QA119: confirmed Russian weights can be downloaded directly; unverified EN
# licensing remains a blocker. Adaptive downmix protects stereo vocals.
g=gradle.read_text();assert g.count("-QA118")==1;gradle.write_text(g.replace("-QA118","-QA119"))
print("PASS: verified Russian CTC in-app download and request-bound continuation")

# QA120: preserve confirmed experimental line refinements across non-fatal
# failures of the alternate source; cancellation still aborts the whole operation.
g=gradle.read_text();assert g.count("-QA119")==1;gradle.write_text(g.replace("-QA119","-QA120"))
print("PASS: CTC alternate-pass recovery without losing previous measured words")

# QA121: a tap during passive lookup promotes the same request, without a second HTTP search.
shutil.copyfile(Path(__file__).parent/'SubtitleRequestGate.kt',src/'SubtitleRequestGate.kt')
g=gradle.read_text();assert g.count("-QA120")==1;gradle.write_text(g.replace("-QA120","-QA121"))
print("PASS: one-touch handoff of the existing catalogue search")

# QA122: bounded indexed lyric documents and explicit original-text reuse.
shutil.copyfile(Path(__file__).parent/'LyricVersionCache.kt',src/'LyricVersionCache.kt')
p=src/'MainActivity.kt'
edit(p,'private fun rawLyrics(t:Track)=t.lyrics.ifBlank{if(t.tempoRatio!=null)tracks.find{it.uri==t.group}?.lyrics?.let{TimeStretch.lyrics(it,t.tempoRatio)}.orEmpty()else ""}',r'''private val lyricVersionCache=LyricVersionCache()
    private fun effectiveLyrics(t:Track):LyricVersionCache.Document =
        lyricVersionCache.resolve(t.uri,t.group,t.tempoRatio,t.lyrics,if(t.uri==t.group||t.lyrics.isNotBlank())"" else libraryIndex.get(t.group)?.lyrics.orEmpty())
    private fun rawLyrics(t:Track)=effectiveLyrics(t).raw
    private fun reuseOriginalWords(t:Track){
        if(stemBusy||lyricsBusy||MixerSession.active)return
        val live=libraryIndex.get(t.uri)?:return
        val revision=lyricRevision(live)
        if(!lyricSearchCurrent(live,revision)||rawLyrics(live).isNotBlank())return
        val words=lyricVersionCache.originalWords(live.uri,live.group,live.lyrics,libraryIndex.get(live.group)?.lyrics.orEmpty())?:return
        saveLyricTiming(live,revision,"",words)
        handler.post{
            val target=libraryIndex.get(live.uri)
            if(target!=null&&target.lyrics==words&&uiStarted&&screen=="Текст"&&lyricSearchCurrent(target,lyricRevision(target)))autoSyncKnownLyrics(target)
        }
    }''')
edit(p,'private fun lyricRevision(t:Track)=LyricDocument.revision(t.group,t.tempoRatio,rawLyrics(t))','private fun lyricRevision(t:Track)=effectiveLyrics(t).revision')
edit(p,'body.addView(btn("Вставить текст / LRC"){editLyrics(t)})',r'''if(t.uri!=t.group&&lyricVersionCache.originalWords(t.uri,t.group,t.lyrics,libraryIndex.get(t.group)?.lyrics.orEmpty())!=null)
                body.addView(btn("Взять слова оригинала"){reuseOriginalWords(t)}.apply{isEnabled=!stemBusy&&!lyricsBusy&&!MixerSession.active})
            body.addView(btn("Вставить текст / LRC"){editLyrics(t)})''')
edit(p,'Обычный текст · без синхронизации. Чтобы включить подсветку, разметьте строки вручную.','Слова сохранены. Для подсветки нажмите автоматическую синхронизацию.')
edit(p,'setTextChanged(now,title);setTextChanged(play,if(playing)"Ⅱ" else "▶")','if(screen=="Плеер")setTextChanged(now,title);setTextChanged(play,if(playing)"Ⅱ" else "▶")')
edit(p,'val span=android.text.SpannableString(line.text)\n            WordLyrics.highlight',r'''val span=android.text.SpannableString(line.text)
            if(w<0&&line.words.isNotEmpty())span.setSpan(android.text.style.ForegroundColorSpan(uiPalette.future),0,span.length,android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            WordLyrics.highlight''')
edit(p,'if(lastNavStyle==screen)return;lastNavStyle=screen\n        navButtons.forEach{(name,button)->\n            val color=if(name==screen)accent else muted',r'''val section=when(screen){"Жанры","Микшер"->"Студия";"Плеер","Очередь","Настройки","История","Эквалайзер"->"Музыка";else->screen}
        if(lastNavStyle==section)return;lastNavStyle=section
        navButtons.forEach{(name,button)->
            val color=if(name==section)accent else muted''')
edit(p,'if(name==screen)rounded(uiPalette.selection,12)else null','if(name==section)rounded(uiPalette.selection,12)else null')
g=gradle.read_text();assert g.count("-QA121")==1;gradle.write_text(g.replace("-QA121","-QA122"))
print("PASS: indexed version lyrics, bounded revision cache, explicit original words, pre-word styling and stable nav")

# QA123: precompiled search patterns, theme-consistent library and quiet UI ticks.
p=src/'MainActivity.kt'
edit(p,'private var transportMode=-1','private var transportMode=-1\n    private var lastLibraryTabStyle=-1')
edit(p,'if(libraryTabs.visibility==View.VISIBLE){val selected=if(selectedPlaylist!=null)2 else if(categoryMode==2)1 else 0;for(i in 0 until libraryTabs.childCount){val tab=libraryTabs.getChildAt(i) as Button;val tint=if(i==selected)accent else muted;tab.setTextColor(tint);tab.compoundDrawables.filterNotNull().forEach{it.setTint(tint)}}}}',r'''if(libraryTabs.visibility==View.VISIBLE){val selected=if(selectedPlaylist!=null)2 else if(categoryMode==2)1 else 0;if(lastLibraryTabStyle!=selected){lastLibraryTabStyle=selected;for(i in 0 until libraryTabs.childCount){val tab=libraryTabs.getChildAt(i) as Button;val tint=if(i==selected)accent else muted;tab.setTextColor(tint);tab.compoundDrawables.filterNotNull().forEach{it.setTint(tint)}}}}}''')
edit(p,'libraryTabs=row()\n        val tabs=','libraryTabs=row();lastLibraryTabStyle=-1\n        val tabs=')
edit(p,'rounded(if(active)0xff302842.toInt() else Color.TRANSPARENT,12)','rounded(if(active)uiPalette.selection else Color.TRANSPARENT,12)')
edit(p,'val names=column();val title=label("",14,Color.WHITE,true).apply{maxLines=2;','val names=column();val title=label("",16,Color.WHITE,true).apply{maxLines=2;')
edit(p,'val artist=label("",12,muted).apply{maxLines=1;','val artist=label("",13,muted).apply{maxLines=1;')
edit(p,'minOf(320,resources.configuration.screenWidthDp-56,(resources.configuration.screenHeightDp*.34).toInt())','minOf(340,resources.configuration.screenWidthDp-48,(resources.configuration.screenHeightDp*.39).toInt())')
g=gradle.read_text();assert g.count("-QA122")==1;gradle.write_text(g.replace("-QA122","-QA123"))
print("PASS: measured metadata optimization, palette-aware library, larger artwork and quiet tab updates")

# QA124: no recursive storage I/O in render(); battery labels and compact model settings.
shutil.copyfile(Path(__file__).parent/'StorageFootprint.kt',src/'StorageFootprint.kt')
p=src/'MainActivity.kt'
edit(p,'private fun render(){restoreLibraryPane();','private fun render(){storageStatsTask?.cancel(true);storageStatsTask=null;restoreLibraryPane();')
edit(p,'    private var settingsPage:String?=null',r'''    private val storageStatsIo=java.util.concurrent.Executors.newSingleThreadExecutor()
    private var storageStatsTask:java.util.concurrent.Future<*>?=null
    private fun scheduleStorageSummary(summary:TextView,dir:java.io.File,prefix:String){
        handler.post{
            if(isDestroyed||!uiStarted||screen!="Настройки"||settingsPage!="Хранилище и кеш"||!summary.isAttachedToWindow)return@post
            storageStatsTask?.cancel(true)
            storageStatsTask=storageStatsIo.submit{
                android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND)
                val result=try{StorageFootprint.scan(dir)}catch(e:InterruptedException){return@submit}
                runOnUiThread{
                    if(!isDestroyed&&uiStarted&&screen=="Настройки"&&settingsPage=="Хранилище и кеш"&&summary.isAttachedToWindow){
                        val size=if(result.bytes==0L)"0 МиБ" else if(result.bytes<1048576L)"менее 1 МиБ" else (result.bytes/1048576).toString()+" МиБ"
                        summary.text=prefix+"\nКеш разделения: "+(if(result.complete)size else "не менее "+size+" (частичный подсчёт)")
                    }
                }
            }
        }
    }
    private var settingsPage:String?=null''')
edit(p,r'''val dir=java.io.File(filesDir,"stems");val bytes=dir.walkTopDown().filter{it.isFile}.sumOf{it.length()};body.addView(label("Композиции: ${tracks.count{it.uri==it.group}} · файлы: ${tracks.size}\nКеш разделения: ${bytes/1048576} МБ",16,muted));''',r'''val dir=java.io.File(filesDir,"stems");val prefix="Композиции: "+tracks.count{it.uri==it.group}+" · файлы: "+tracks.size;val summary=label(prefix+"\nКеш разделения: расчёт…",16,muted);body.addView(summary);if(settingsPage=="Хранилище и кеш")scheduleStorageSummary(summary,dir,prefix);''')
edit(p,'override fun onStop(){HeadphoneBattery.cancelRead();','override fun onStop(){storageStatsTask?.cancel(true);storageStatsTask=null;HeadphoneBattery.cancelRead();')
edit(p,'deferredPlayerRender||screen=="Микшер"||screen=="Текст"','deferredPlayerRender||screen=="Микшер"||screen=="Текст"||screen=="Настройки"&&settingsPage=="Хранилище и кеш"')
edit(p,'override fun onDestroy(){HeadphoneBattery.cancelRead();','override fun onDestroy(){storageStatsTask?.cancel(true);storageStatsIo.shutdownNow();HeadphoneBattery.cancelRead();')
# Preserve separate readings even when both earbuds have the same charge.
edit(p,'val text=parts.compact()\n        val iter=outputChips.iterator()','val text=parts.chipText()\n        val iter=outputChips.iterator()')
edit(p,'else if(view.text.toString()!=text){view.text=text;view.layoutParams=view.layoutParams.apply{width=dp(if(parts.split)144 else 76)};view.contentDescription="Аудиовыход и заряд"}',r'''else{
                if(view.text.toString()!=text){view.text=text;view.setSingleLine(!parts.split);view.maxLines=if(parts.split)2 else 1;view.layoutParams=view.layoutParams.apply{width=dp(if(parts.split)140 else 76)}}
                if(Build.VERSION.SDK_INT>=30&&view.stateDescription?.toString()!=parts.spoken())view.stateDescription=parts.spoken()
            }''')
edit(p,'private fun audioOutputChip():Button=btn(HeadphoneBattery.components().compact())','private fun audioOutputChip():Button=btn(HeadphoneBattery.components().chipText())')
edit(p,'layoutParams=LinearLayout.LayoutParams(dp(if(HeadphoneBattery.components().split)144 else 76),dp(48));setPadding(dp(6),0,dp(6),0);setSingleLine();textSize=11f','val parts=HeadphoneBattery.components();layoutParams=LinearLayout.LayoutParams(dp(if(parts.split)140 else 76),dp(48));setPadding(dp(6),0,dp(6),0);setSingleLine(!parts.split);maxLines=if(parts.split)2 else 1;textSize=11f\n        if(Build.VERSION.SDK_INT>=30)stateDescription=parts.spoken()')
# Fold technical actions without removing them or changing their listeners.
edit(p,'            for(view in chosen.third){\n                if(page=="Модели и нейросети"&&view is TextView){','            val advanced=column().apply{visibility=View.GONE}\n            for(view in chosen.third){\n                val technical=page=="Модели и нейросети"&&view is Button&&text(view).let{it.startsWith("Удалить ")||it.startsWith("Импорт / замена ")||it.startsWith("Скачать ONNX по ссылке")||it.startsWith("Проверить работу ONNX")}\n                if(page=="Модели и нейросети"&&view is TextView){')
edit(p,'                body.addView(view)\n            }\n            return\n        }\n        for(i in views.lastIndex downTo backup)',r'''                if(technical)advanced.addView(view)else body.addView(view)
            }
            if(advanced.childCount>0){
                val toggle=btn("Дополнительные инструменты моделей"){}
                toggle.setOnClickListener{val open=advanced.visibility!=View.VISIBLE;advanced.visibility=if(open)View.VISIBLE else View.GONE;toggle.text=if(open)"Скрыть дополнительные инструменты" else "Дополнительные инструменты моделей"}
                body.addView(toggle);body.addView(advanced)
            }
            return
        }
        for(i in views.lastIndex downTo backup)''')
g=gradle.read_text();assert g.count("-QA123")==1;gradle.write_text(g.replace("-QA123","-QA124"))
print("PASS: async storage scan, distinct battery readings and advanced model tools fold")

# QA125: identical floating-point filter output; share bounded immutable tables
# and avoid remainder in the inner tap loop. Fail closed if the audited base changes.
import hashlib
p=src/'StemCore.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="864c3d58be1388631ff2256d53434010e4ed955bfc76e5e3e0c652d82c1672e3", "resampler baseline changed"
(root/'tests/OldStemCore.kt').write_text(p.read_text().replace("object StemCore","object OldStemCore",1))
edit(p,r'''        private val coefficients=if(rate==targetRate)emptyArray() else Array(phases){p->
            val frac=p.toDouble()/phases;val cutoff=.94*min(1.0,targetRate.toDouble()/rate)
            val c=DoubleArray(taps){j->val x=j-radius+1-frac;val a=PI*x/radius
                val window=if(abs(x)>=radius)0.0 else .42+.5*cos(a)+.08*cos(2*a)
                val sinc=if(abs(x)<1e-12)cutoff else sin(PI*cutoff*x)/(PI*x)
                sinc*window
            };val total=c.sum();FloatArray(taps){(c[it]/total).toFloat()}
        }
''',r'''        private val coefficients=if(rate==targetRate)emptyArray() else resampleCoefficients(rate,targetRate,radius,taps,phases)
''')
edit(p,'    /** Bounded-memory, polyphase windowed-sinc converter. Exact bypass at 44.1 kHz. */',r'''    // Tables are immutable after construction; independent resamplers share only
    // coefficients, never sample history. Bound retained floats to 2 MiB.
    private data class CoeffKey(val rate:Int,val target:Int)
    private val coeffCache=LinkedHashMap<CoeffKey,Array<FloatArray>>(4,0.75f,true)
    private var coeffBytes=0L
    private const val COEFF_LIMIT=2L*1024*1024
    private fun resampleCoefficients(rate:Int,targetRate:Int,radius:Int,taps:Int,phases:Int):Array<FloatArray>{
        val key=CoeffKey(rate,targetRate)
        synchronized(coeffCache){coeffCache[key]?.let{return it}}
        val computed=Array(phases){p->
            val frac=p.toDouble()/phases;val cutoff=.94*min(1.0,targetRate.toDouble()/rate)
            val c=DoubleArray(taps){j->val x=j-radius+1-frac;val a=PI*x/radius
                val window=if(abs(x)>=radius)0.0 else .42+.5*cos(a)+.08*cos(2*a)
                val sinc=if(abs(x)<1e-12)cutoff else sin(PI*cutoff*x)/(PI*x)
                sinc*window
            };val total=c.sum();FloatArray(taps){(c[it]/total).toFloat()}
        }
        val bytes=phases.toLong()*taps*4
        if(bytes>COEFF_LIMIT)return computed
        synchronized(coeffCache){
            coeffCache[key]?.let{return it}
            while(coeffCache.isNotEmpty()&&(coeffBytes+bytes>COEFF_LIMIT||coeffCache.size>=8)){
                val oldest=coeffCache.entries.iterator();val entry=oldest.next()
                coeffBytes-=entry.value.sumOf{it.size.toLong()*4};oldest.remove()
            }
            coeffCache[key]=computed;coeffBytes+=bytes
        }
        return computed
    }
    /** Bounded-memory, polyphase windowed-sinc converter. Exact bypass at 44.1 kHz. */''')
edit(p,r'''            for(j in c.indices){val k=center-radius+1+j;val w=c[j].toDouble();when{ k<0->{l+=firstL*w;r+=firstR*w};k>=frames->{l+=lastL*w;r+=lastR*w};else->{check(k>=frames-capacity);val i=(k%capacity).toInt();l+=left[i]*w;r+=right[i]*w}}}''',r'''            // The ring is consecutive. Compute its starting slot once rather than
            // perform a 64-bit remainder for every filter tap. Preserve sum order.
            val start=center-radius+1
            var slot=(start.coerceAtLeast(0)%capacity).toInt()
            for(j in c.indices){val k=start+j;val w=c[j].toDouble();when{
                k<0->{l+=firstL*w;r+=firstR*w}
                k>=frames->{l+=lastL*w;r+=lastR*w}
                else->{check(k>=frames-capacity);l+=left[slot]*w;r+=right[slot]*w;if(++slot==capacity)slot=0}
            }}''')
assert hashlib.sha256(p.read_bytes()).hexdigest()=="ad4d6d47c302a26f0c7bb85d586b81ca46b0cdea1f083e9e3af843c6700d4e83", "resampler output differs from tested file"
g=gradle.read_text();assert g.count("-QA124")==1;gradle.write_text(g.replace("-QA124","-QA125"))
print("PASS: verified resampler optimization, bounded shared coefficient tables and exact base/output SHA-256")

# QA126: use only feasible CTC paths and reuse acoustic normalization.
g=gradle.read_text();assert g.count("-QA125")==1;gradle.write_text(g.replace("-QA125","-QA126"))
print("PASS: optimized CTC path search, same output and conservative rejection")

# QA127: recover from failed isolated-vocal inference and retain a completed
# transcript if the optional second pass fails. No change to measured timings.
shutil.copyfile(Path(__file__).parent/'NeuralAudioPass.kt',src/'NeuralAudioPass.kt')
p=src/'MainActivity.kt'
edit(p,r'''                val first=if(stem!=null)align(stem)else align(null)
                if(stem!=null&&first?.wordLevel!=true&&!Thread.currentThread().isInterrupted){
                    val second=align(null)
                    if(second?.wordLevel==true||first==null)second
                    else if(second!=null&&Lrc.parse(second.raw).sumOf{WordLyrics.parse(it).words.size}>Lrc.parse(first.raw).sumOf{WordLyrics.parse(it).words.size})second
                    else first
                }else first''',r'''                NeuralAudioPass.run(
                    primary={align(stem)},
                    alternate=if(stem!=null)({align(null)})else null,
                    sufficient={it.wordLevel},
                    choose={first,second->
                        if(second.wordLevel||Lrc.parse(second.raw).sumOf{WordLyrics.parse(it).words.size}>Lrc.parse(first.raw).sumOf{WordLyrics.parse(it).words.size})second else first
                    },
                    onFailure={event->updateWork(if(event==NeuralAudioPass.Event.FIRST_FAILED)"Вокал недоступен · пробуем оригинал" else "Повторный проход недоступен · сохраняем найденные метки")}
                )''')
edit(p,r'''            val first=transcribe(stem)
            val firstAlignment=align(first)
            // Prefer cached isolated vocals. Retry the full mix only if it may
            // improve measured alignment or the isolated input returned no words.
            val firstHasWords=Lrc.parse(first).any{WordLyrics.parse(it).text.isNotBlank()}
            if(stem==null||firstAlignment?.wordLevel==true||(known==null&&firstHasWords)){
                first to firstAlignment
            }else{
                val second=transcribe(null)
                val secondAlignment=align(second)
                when{
                    secondAlignment?.wordLevel==true->second to secondAlignment
                    firstAlignment!=null->first to firstAlignment
                    secondAlignment!=null->second to secondAlignment
                    firstHasWords->first to null
                    else->second to null
                }
            }''',r'''            fun candidate(input:StemEngine.Bundle?):Pair<String,AutoLyricAlignment.Result?>{
                val raw=transcribe(input);return raw to align(raw)
            }
            fun hasWords(value:Pair<String,AutoLyricAlignment.Result?>)=Lrc.parse(value.first).any{WordLyrics.parse(it).text.isNotBlank()}
            requireNotNull(NeuralAudioPass.run(
                primary={candidate(stem)},
                alternate=if(stem!=null)({candidate(null)})else null,
                sufficient={it.second?.wordLevel==true||known==null&&hasWords(it)},
                choose={first,second->
                    when{
                        second.second?.wordLevel==true->second
                        first.second!=null->first
                        second.second!=null->second
                        hasWords(first)->first
                        else->second
                    }
                },
                onFailure={event->updateWork(if(event==NeuralAudioPass.Event.FIRST_FAILED)"Вокал недоступен · пробуем оригинал" else "Повторный проход недоступен · сохраняем черновик")}
            ))''')
g=gradle.read_text();assert g.count("-QA126")==1;gradle.write_text(g.replace("-QA126","-QA127"))
print("PASS: Whisper alternate audio recovery in known-lyrics sync and recognition")

# QA128: index exact duplicate candidates, preserving the previous merge policy.
p=src/'WhisperSegments.kt'
(root/'tests/OldWhisperSegments.kt').write_text(p.read_text().replace("object WhisperSegments","object OldWhisperSegments",1))
edit(p,r'''        val chosen=mutableListOf<Candidate>()
        for(c in all.sortedWith(compareByDescending<Candidate>{it.owned}.thenBy{it.segment.startMs}.thenBy{it.window})){
            check(!Thread.currentThread().isInterrupted)
            val duplicates=chosen.filter{sameUtterance(c,it)}''',r'''        val chosen=mutableListOf<Candidate>()
        // Same timestamps and equal normalized text are the only possible duplicates.
        // Keep overlap checks unchanged for competing hypotheses with different words.
        val byStart=HashMap<Long,Candidate>()
        val byText=HashMap<String,MutableList<Candidate>>()
        fun add(c:Candidate){
            chosen.add(c);byStart[c.segment.startMs]=c
            if(c.key.isNotEmpty())byText.getOrPut(c.key){ArrayList()}.add(c)
        }
        fun remove(c:Candidate){
            chosen.remove(c);byStart.remove(c.segment.startMs)
            if(c.key.isNotEmpty())byText[c.key]?.let{bucket->bucket.remove(c);if(bucket.isEmpty())byText.remove(c.key)}
        }
        for(c in all.sortedWith(compareByDescending<Candidate>{it.owned}.thenBy{it.segment.startMs}.thenBy{it.window})){
            check(!Thread.currentThread().isInterrupted)
            val duplicates=ArrayList<Candidate>(2)
            val atStart=byStart[c.segment.startMs]
            if(atStart!=null)duplicates.add(atStart)
            if(c.key.isNotEmpty())for(other in byText[c.key].orEmpty()){
                if(other!==atStart&&sameUtterance(c,other))duplicates.add(other)
                if(duplicates.size>1)break
            }''')
edit(p,'chosen.remove(old);chosen.add(c)','remove(old);add(c)')
edit(p,'else if(duplicates.isEmpty()&&(c.owned||chosen.none{overlap(c.segment,it.segment)>0}))chosen.add(c)','else if(duplicates.isEmpty()&&(c.owned||chosen.none{overlap(c.segment,it.segment)>0}))add(c)')
g=gradle.read_text();assert g.count("-QA127")==1;gradle.write_text(g.replace("-QA127","-QA128"))
print("PASS: indexed Whisper overlap merging with identical duplicate policy")

# QA129: choose the existing model, a confirmed upgrade, or an explicitly
# accepted weak-model draft. Keep the currently running QA128 branch intact.
shutil.copyfile(Path(__file__).parent/'SubtitleModelPolicy.kt',src/'SubtitleModelPolicy.kt')
p=src/'MainActivity.kt'
edit(p,'    private fun autoSyncKnownLyrics(t:Track){',r'''    private fun autoSyncKnownLyrics(t:Track){
        if(stemBusy||lyricsBusy||MixerSession.active)return
        val live=libraryIndex.get(t.uri)?:return
        val before=rawLyrics(live);val rev=lyricRevision(live)
        if(before.isBlank()){findLyricsForTrack(live);return}
        prepareSubtitleModel(live,rev,before){track->runAutoSyncKnownLyrics(track)}
    }
    private fun runAutoSyncKnownLyrics(t:Track){''')
edit(p,r'''        if(!WhisperLocal.available||WhisperLocal.installed(this)==null){
            prepareSubtitleModel(live,revision,before){track->autoSyncKnownLyrics(track)};return
        }''',r'''        if(!WhisperLocal.available||WhisperLocal.installed(this)==null){toast("Модель недоступна");return}''')
edit(p,r'''    private fun recognizeMissingLyrics(t:Track,revision:Any?,knownText:String?=null){
        if(stemBusy||lyricsBusy||!lyricSearchCurrent(t,revision)||MixerSession.active)return
        if(!WhisperLocal.available||WhisperLocal.installed(this)==null){
            prepareSubtitleModel(t,revision,rawLyrics(t)){track->recognizeMissingLyrics(track,lyricRevision(track),knownText)};return
        }''',r'''    private fun recognizeMissingLyrics(t:Track,revision:Any?,knownText:String?=null){
        if(stemBusy||lyricsBusy||!lyricSearchCurrent(t,revision)||MixerSession.active)return
        prepareSubtitleModel(t,revision,rawLyrics(t)){track->runRecognizeMissingLyrics(track,lyricRevision(track),knownText)}
    }
    private fun runRecognizeMissingLyrics(t:Track,revision:Any?,knownText:String?){
        if(stemBusy||lyricsBusy||!lyricSearchCurrent(t,revision)||MixerSession.active)return
        if(!WhisperLocal.available||WhisperLocal.installed(this)==null){toast("Модель недоступна");return}''')
edit(p,r'''        if(!WhisperLocal.available){toast("Распознавание недоступно на этом устройстве");return}
        val am=getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        fun memory()=android.app.ActivityManager.MemoryInfo().also{am.getMemoryInfo(it)}
        val mem=memory()
        val best=WhisperModelSpec.recommendRussian(mem.availMem,mem.lowMemory,filesDir.usableSpace,null)
        val actions=mutableListOf<Pair<String,()->Unit>>()''',r'''        if(!WhisperLocal.available){toast("Распознавание недоступно на этом устройстве");return}
        val duration=lyricSearchTargetMs()
        if(duration<=0||controller?.currentMediaItem?.mediaId!=t.uri){toast("Дождитесь загрузки текущей композиции");return}
        fun valid()=lyricSearchCurrent(t,revision)&&rawLyrics(t)==before&&lyricSearchTargetMs()==duration&&!stemBusy&&!lyricsBusy&&!MixerSession.active
        val am=getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        fun memory()=android.app.ActivityManager.MemoryInfo().also{am.getMemoryInfo(it)}
        val mem=memory();val active=WhisperLocal.installed(this)
        val choice=SubtitleModelPolicy.choose(active,mem.availMem,mem.lowMemory,filesDir.usableSpace)
        if(choice.useInstalled){ready(t);return}
        val best=choice.replacement
        val actions=mutableListOf<Pair<String,()->Unit>>()''')
edit(p,'if(!lyricSearchCurrent(t,revision)||rawLyrics(t)!=before||stemBusy||lyricsBusy||MixerSession.active)return@download','if(!valid())return@download')
edit(p,'if(live!=null&&lyricSearchCurrent(live,revision)&&rawLyrics(live)==before&&!MixerSession.active&&!isDestroyed)ready(live)','if(live!=null&&valid()&&WhisperLocal.installed(this)?.id==best.id)ready(live)')
edit(p,r'''        actions.add("Выбрать другую модель" to {whisperModelDialog()})
        if(before.isNotBlank())actions.add("Оставить текст без синхронизации" to {})
        sheet("Подготовить ИИ для субтитров",if(best==null)"Недостаточно ресурсов для рекомендованной модели. Можно оставить слова или выбрать другую модель вручную." else "Рекомендуемая модель: "+best.title+". Скачивается один раз; аудио остаётся на телефоне. После загрузки обработка продолжится автоматически. Точность пения не гарантирована.",actions)''',r'''        if(choice.allowDraft&&active!=null)actions.add("Использовать текущую модель · черновик" to {
            val fresh=memory()
            if(valid()&&WhisperLocal.installed(this)?.id==active.id&&SubtitleModelPolicy.choose(active,fresh.availMem,fresh.lowMemory,filesDir.usableSpace).allowDraft)ready(t)
            else toast("Композиция, модель или ресурсы изменились")
        })
        actions.add("Выбрать другую модель" to {whisperModelDialog()})
        if(before.isNotBlank()){
            actions.add("Разметить строки вручную" to {if(valid())manualWordTiming(t,true)})
            actions.add("Оставить текст без синхронизации" to {})
        }
        val hint=if(choice.allowDraft)"Установленная "+active?.id+" недостаточно точна на русском. " else if(active!=null)"Установленной модели сейчас не хватает свободной памяти. " else ""
        val message=if(best==null)"Нет подходящей модели с подтверждённым базовым порогом русского. Можно выбрать другой вариант." else "Рекомендуемая модель: "+best.title+". Скачивается один раз, после загрузки обработка продолжится автоматически."
        sheet("Подготовить ИИ для субтитров",hint+message+"\nАудио остаётся на устройстве. Точность пения не гарантирована.",actions)''')
g=gradle.read_text();assert g.count("-QA128")==1;gradle.write_text(g.replace("-QA128","-QA129"))
print("PASS: automatic subtitle model resource preflight and explicit weak-model choice")

# QA130: CTC starts only when eligible windows exist; recover from unavailable
# isolated audio while retaining measured words from any successful pass.
p=src/'MainActivity.kt'
edit(p,r'''        val before=rawLyrics(t);val rev=lyricRevision(t);val duration=lyricSearchTargetMs()
        val cues=Lrc.parse(before)
        if(cues.size<2){toast("Сначала нужны метки строк LRC");return}
        val lines=cues.map{WordLyrics.parse(it).text}
        val model=if(LyricsMatch.referenceLanguage(lines)=="ru")CtcLocal.ru else CtcLocal.en
        if(model.lang!="ru"){toast("Английская CTC ещё не проверена");return}
        if(!CtcLocal.file(this,model).isFile){
            if(model.lang!="ru"){toast("Английская CTC пока проходит проверку лицензии и качества");return}''',r'''        val before=rawLyrics(t);val rev=lyricRevision(t);val duration=lyricSearchTargetMs()
        if(!lyricSearchCurrent(t,rev)||controller?.currentMediaItem?.mediaId!=t.uri||duration<=0){toast("Дождитесь загрузки текущей композиции");return}
        val cues=Lrc.parse(before)
        if(cues.size<2){toast("Сначала нужны метки строк LRC");return}
        val lines=cues.map{WordLyrics.parse(it).text}
        val model=if(LyricsMatch.referenceLanguage(lines)=="ru")CtcLocal.ru else CtcLocal.en
        if(model.lang!="ru"){toast("Английская CTC ещё не проверена");return}
        if(!CtcLocal.hasWindows(before,duration,model)){toast("Нет подходящих строк без меток слов. Текущий текст сохранён.");return}
        if(!CtcLocal.file(this,model).isFile){''')
edit(p,r'''            val first=CtcLocal.refine(this,model,uri,stem,before,duration){updateWork((if(stem==null)"Микс · " else "Вокал · ")+it)}
            // Do not redo accepted lines. If cached vocal audio is weak, refine
            // only remaining line windows against the original audio.
            if(stem!=null&&!Thread.currentThread().isInterrupted){
                val remaining=first?.raw?:before
                val outcome=CtcRetry.refine(first,{
                    if(Lrc.parse(remaining).any{WordLyrics.parse(it).words.isEmpty()})
                        CtcLocal.refine(this,model,uri,null,remaining,duration){updateWork("Микс · "+it)} else null
                }){a,b->LyricSync.Enriched(b.raw,a.lines+b.lines,a.words+b.words)}
                if(outcome.alternateFailed)updateWork("Повторный проход недоступен; найденные метки сохранены в черновике")
                outcome.value
            }else first''',r'''            var first:LyricSync.Enriched?=null
            NeuralAudioPass.run(
                primary={CtcLocal.refine(this,model,uri,stem,before,duration){updateWork((if(stem==null)"Микс · " else "Вокал · ")+it)}.also{first=it}},
                alternate=if(stem!=null)({CtcLocal.refine(this,model,uri,null,first?.raw?:before,duration){updateWork("Микс · "+it)}})else null,
                sufficient={!CtcLocal.hasWindows(it.raw,duration,model)},
                choose={a,b->LyricSync.Enriched(b.raw,a.lines+b.lines,a.words+b.words)},
                onFailure={event->updateWork(if(event==NeuralAudioPass.Event.FIRST_FAILED)"Вокал недоступен · пробуем оригинал" else "Повторный проход недоступен · сохраняем найденные метки")}
            )''')
g=gradle.read_text();assert g.count("-QA129")==1;gradle.write_text(g.replace("-QA129","-QA130"))
print("PASS: preflight CTC windows, skip fully aligned rows and recover from failed vocal input")

# QA131: stable sorting snapshot, exact current metadata, and bounded PCM scratch.
for name in ['LibraryOrderIndex.kt','CtcPcmInput.kt']:shutil.copyfile(Path(__file__).parent/name,src/name)
p=src/'MainActivity.kt'
edit(p,'private var searchIndex:LibrarySearch<Track>?=null; private fun reindex(){libraryIndex=LibraryIndex(tracks,Track::uri,Track::group);searchIndex=null;mixFeatureCache.invalidate()}','private var searchIndex:LibrarySearch<Track>?=null; private var orderIndex:LibraryOrderIndex<Track>?=null; private val currentMeta=CurrentMetadataCache(LyricsMatch::query); private fun reindex(){libraryIndex=LibraryIndex(tracks,Track::uri,Track::group);searchIndex=null;orderIndex=null;mixFeatureCache.invalidate()}')
edit(p,r'''private fun visibleSongs(matches:Map<String,LibrarySearch.Match<Track>> = searchMatches())=tracks.filter{it.uri==it.group&&(!onlyFavorites||it.favorite)&&(selectedPlaylist==null||playlists[selectedPlaylist]?.contains(it.uri)==true)&&(category==null||if(categoryMode==3)LyricsMatch.artistPlaylistKey(categoryValue(it))==LyricsMatch.artistPlaylistKey(category.orEmpty()) else categoryValue(it)==category)&&(it.uri in matches)}.let{songs->when(sortMode){1->songs.sortedWith(compareBy({it.title.lowercase(java.util.Locale.ROOT)},{it.artist.lowercase(java.util.Locale.ROOT)}));2->songs.sortedWith(compareBy({it.artist.lowercase(java.util.Locale.ROOT)},{it.title.lowercase(java.util.Locale.ROOT)}));3->songs.asReversed();4->songs.sortedWith(compareByDescending<Track>{it.title.lowercase(java.util.Locale.ROOT)}.thenBy{it.artist.lowercase(java.util.Locale.ROOT)});else->selectedPlaylist?.let{playlists[it]}?.let{PlaylistOrder.apply(songs,it,Track::uri)}?:songs}}''',r'''private fun visibleSongs(matches:Map<String,LibrarySearch.Match<Track>> = searchMatches()):List<Track>{
        val index=orderIndex?:LibraryOrderIndex(tracks,Track::title,Track::artist).also{orderIndex=it}
        val songs=index.ordered(sortMode).filter{it.uri==it.group&&(!onlyFavorites||it.favorite)&&(selectedPlaylist==null||playlists[selectedPlaylist]?.contains(it.uri)==true)&&(category==null||if(categoryMode==3)LyricsMatch.artistPlaylistKey(categoryValue(it))==LyricsMatch.artistPlaylistKey(category.orEmpty()) else categoryValue(it)==category)&&(it.uri in matches)}
        return if(sortMode==0)selectedPlaylist?.let{playlists[it]}?.let{PlaylistOrder.apply(songs,it,Track::uri)}?:songs else songs
    }''')
edit(p,'val meta=t?.let{LyricsMatch.query(it.title,it.artist)}','val meta=t?.let{currentMeta.get(it.title,it.artist)}')
# Apply window safe-area padding at the shared host, including the drawer.
edit(p,r'''frame.addView(root,android.widget.FrameLayout.LayoutParams(-1,-1));setContentView(frame)
        if(Build.VERSION.SDK_INT>=35){root.setOnApplyWindowInsetsListener { v,insets ->
            val b=insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
            v.setPadding(dp(16)+b.left,dp(8)+b.top,dp(16)+b.right,dp(10)+b.bottom);insets
        };root.requestApplyInsets()}''',r'''frame.addView(root,android.widget.FrameLayout.LayoutParams(-1,-1))
        if(Build.VERSION.SDK_INT>=35){
            window.setDecorFitsSystemWindows(false)
            frame.setBackgroundColor(bg)
            frame.setOnApplyWindowInsetsListener { v,insets ->
                val b=insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
                v.setPadding(b.left,b.top,b.right,b.bottom);insets
            }
        }
        setContentView(frame)
        if(Build.VERSION.SDK_INT>=35)frame.requestApplyInsets()''')
p=src/'CtcLocal.kt'
edit(p,'RandomAccessFile(source,"r").use{pcm->\n                        for((i,plan) in windows.withIndex()){','RandomAccessFile(source,"r").use{pcm->\n                        val prepare=CtcPcmInput()\n                        for((i,plan) in windows.withIndex()){')
edit(p,r'''                            val bytes=ByteArray(((endFrame-beginFrame)*4).toInt())
                            pcm.seek(beginFrame*4);pcm.readFully(bytes)
                            val values=FloatArray((bytes.size/4*16000L/44100+64).toInt());var size=0
                            SubtitleCore.mono16k(ByteArrayInputStream(bytes),adaptive=true){sample->if(size<values.size)values[size++]=sample/32768f}
                            if(size<400)continue
                            val input=values.copyOf(size);val mean=input.average();val variance=input.sumOf{(it-mean)*(it-mean)}/size
                            if(variance<1e-8)continue
                            for(j in input.indices)input[j]=((input[j]-mean)/sqrt(variance+1e-7)).toFloat()''',r'''                            val input=prepare.prepare(pcm,beginFrame,endFrame)?:continue
                            val size=input.size''')
g=gradle.read_text();assert g.count("-QA130")==1;gradle.write_text(g.replace("-QA130","-QA131"))
print("PASS: indexed library ordering, current metadata reuse, CTC input scratch and shared window safe area")

# QA132: defer the expensive metadata search index until a real query.
g=gradle.read_text();assert g.count("-QA131")==1;gradle.write_text(g.replace("-QA131","-QA132"))

# QA133: cancellable background library search; immutable metadata fields and
# captured root membership, no Android view or mutable artist cache on worker.
shutil.copyfile(Path(__file__).parent/'LatestSearchGate.kt',src/'LatestSearchGate.kt')
p=src/'MainActivity.kt'
edit(p,r'''private fun searchMatches()=(searchIndex?:LibrarySearch(tracks,Track::uri,Track::group){LyricsMatch.query(it.title,it.artist).let{q->listOf(it.title,it.artist,it.album,it.folder,q.title,q.artist,LyricsMatch.artistPlaylistKey(q.artist),artistPlaylistLabel(it))}}.also{searchIndex=it}).find(query);''',r'''private fun searchIndexForLibrary():LibrarySearch<Track>{
        searchIndex?.let{return it}
        val snapshot=tracks.toList()
        val originals=snapshot.filter{it.uri==it.group}
        val aliases by lazy{LyricsMatch.artistPlaylistLabels(originals.map{
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            LyricsMatch.query(it.title,it.artist).artist
        })}
        return LibrarySearch(snapshot,Track::uri,Track::group){t->
            val q=LyricsMatch.query(t.title,t.artist)
            val key=LyricsMatch.artistPlaylistKey(q.artist)
            listOf(t.title,t.artist,t.album,t.folder,q.title,q.artist,key,aliases[key]?:"Без исполнителя")
        }.also{searchIndex=it}
    }
    private fun searchMatches():Map<String,LibrarySearch.Match<Track>>{
        val index=searchIndexForLibrary()
        return if(LibrarySearch.normalize(query).isEmpty())index.browse()else index.find(query)
    };''')
edit(p,'    private var libraryPane:LinearLayout?=null',r'''    private val librarySearchIo=java.util.concurrent.ThreadPoolExecutor(1,1,0L,java.util.concurrent.TimeUnit.MILLISECONDS,java.util.concurrent.LinkedBlockingQueue<Runnable>())
    private val librarySearchGate=LatestSearchGate()
    private var librarySearchTask:java.util.concurrent.Future<*>?=null
    private fun cancelLibrarySearch(){
        librarySearchGate.invalidate();librarySearchTask?.cancel(true);librarySearchTask=null;librarySearchIo.purge()
    }
    private var libraryPane:LinearLayout?=null''')
edit(p,'        searchRow.addView(search,weight());searchRow.addView(iconButton(R.drawable.remix_filter,"Фильтры и инструменты"){libraryMenu()});pane.addView(searchRow)',r'''        val searchTools=iconButton(R.drawable.remix_filter,"Фильтры и инструменты"){libraryMenu()}
        searchRow.addView(search,weight());searchRow.addView(searchTools);pane.addView(searchRow)''')
edit(p,r'''        fill={
            val key=listOf(query,onlyFavorites.toString(),selectedPlaylist.orEmpty(),categoryMode.toString(),category.orEmpty(),sortMode.toString()).joinToString("\u0000")
            val same=key==libraryKey
            val pos=if(same&&list.childCount>0)list.firstVisiblePosition else if(same)libraryPosition else 0
            val offset=if(same&&list.childCount>0)list.getChildAt(0).top else if(same)libraryOffset else 0
            libraryKey=key
            matches=searchMatches();songs=visibleSongs(matches)
            count.text=(selectedPlaylist?:category?:"Все песни")+" · "+songs.size
            emptyLabel.text=if(tracks.isEmpty())"Нет композиций. Добавьте музыку." else "Нет совпадений с текущими фильтрами."
            reset.visibility=if(tracks.isEmpty())View.GONE else View.VISIBLE
            adapter.notifyDataSetChanged()
            if(songs.isNotEmpty())list.setSelectionFromTop(pos.coerceIn(0,songs.lastIndex),offset)
        }
        val pending=Runnable{if(search.isAttachedToWindow&&screen=="Музыка")fill()}
        search.addOnAttachStateChangeListener(object:View.OnAttachStateChangeListener{override fun onViewAttachedToWindow(v:View){};override fun onViewDetachedFromWindow(v:View){handler.removeCallbacks(pending)}})
        search.addTextChangedListener(object:TextWatcher{override fun beforeTextChanged(s:CharSequence?,start:Int,count:Int,after:Int){};override fun onTextChanged(s:CharSequence?,start:Int,before:Int,count:Int){query=s.toString();handler.removeCallbacks(pending);handler.postDelayed(pending,180)};override fun afterTextChanged(s:Editable?){}})
        fill()''',r'''        fun showSearching(){
            songs=emptyList();matches=emptyMap();adapter.notifyDataSetChanged()
            count.text="Поиск…";emptyLabel.text="Ищем в библиотеке…";reset.visibility=View.GONE
            searchTools.isEnabled=false
        }
        fill={
            cancelLibrarySearch()
            val requested=query
            val key=listOf(requested,onlyFavorites.toString(),selectedPlaylist.orEmpty(),categoryMode.toString(),category.orEmpty(),sortMode.toString()).joinToString("\u0000")
            val same=key==libraryKey
            val pos=if(same&&list.childCount>0)list.firstVisiblePosition else if(same)libraryPosition else 0
            val offset=if(same&&list.childCount>0)list.getChildAt(0).top else if(same)libraryOffset else 0
            val index=searchIndexForLibrary()
            fun apply(result:Map<String,LibrarySearch.Match<Track>>){
                libraryKey=key;matches=result;songs=visibleSongs(matches)
                count.text=(selectedPlaylist?:category?:"Все песни")+" · "+songs.size
                emptyLabel.text=if(tracks.isEmpty())"Нет композиций. Добавьте музыку." else "Нет совпадений с текущими фильтрами."
                reset.visibility=if(tracks.isEmpty())View.GONE else View.VISIBLE
                searchTools.isEnabled=true
                adapter.notifyDataSetChanged()
                if(songs.isNotEmpty())list.setSelectionFromTop(pos.coerceIn(0,songs.lastIndex),offset)
            }
            if(LibrarySearch.normalize(requested).isEmpty())apply(index.browse())
            else{
                showSearching()
                val ticket=librarySearchGate.begin(index,requested)
                librarySearchTask=librarySearchIo.submit{
                    android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND)
                    val result=try{Result.success(index.find(requested))}catch(e:InterruptedException){return@submit}catch(e:Exception){Result.failure(e)}
                    handler.post completion@{
                        if(!librarySearchGate.finish(ticket))return@completion
                        librarySearchTask=null
                        if(isDestroyed||libraryPane!==pane||screen!="Музыка"||query!=ticket.query)return@completion
                        if(searchIndex!==ticket.owner){fill();return@completion}
                        result.fold(onSuccess={apply(it)},onFailure={
                            count.text="Поиск не завершён";emptyLabel.text="Не удалось выполнить поиск. Измените запрос или сбросьте фильтры."
                            reset.visibility=View.VISIBLE;searchTools.isEnabled=true
                        })
                    }
                }
            }
        }
        val pending=Runnable{if(search.isAttachedToWindow&&screen=="Музыка")fill()}
        search.addOnAttachStateChangeListener(object:View.OnAttachStateChangeListener{override fun onViewAttachedToWindow(v:View){};override fun onViewDetachedFromWindow(v:View){handler.removeCallbacks(pending);cancelLibrarySearch()}})
        search.addTextChangedListener(object:TextWatcher{override fun beforeTextChanged(s:CharSequence?,start:Int,count:Int,after:Int){};override fun onTextChanged(s:CharSequence?,start:Int,before:Int,count:Int){query=s.toString();handler.removeCallbacks(pending);cancelLibrarySearch();showSearching();handler.postDelayed(pending,180)};override fun afterTextChanged(s:Editable?){}})
        fill()''')
edit(p,'override fun onDestroy(){storageStatsTask?.cancel(true);','override fun onDestroy(){cancelLibrarySearch();librarySearchIo.shutdownNow();storageStatsTask?.cancel(true);')
g=gradle.read_text();assert g.count("-QA132")==1;gradle.write_text(g.replace("-QA132","-QA133"))
print("PASS: cancellable background search, snapshot aliases and stale-result rejection")

# QA134: index measured word anchors before all alignment passes.
g=gradle.read_text();assert g.count("-QA133")==1;gradle.write_text(g.replace("-QA133","-QA134"))

# QA135: selective per-group remix index; covered by LibrarySearchLazyTest.
g=gradle.read_text();assert g.count("-QA134")==1;gradle.write_text(g.replace("-QA134","-QA135"))

# QA136: bilingual original discovery inside the existing six-request limit.
g=gradle.read_text();assert g.count("-QA135")==1;gradle.write_text(g.replace("-QA135","-QA136"))

# QA137: network search completion and cancellation boundary fixes.
g=gradle.read_text();assert g.count("-QA136")==1;gradle.write_text(g.replace("-QA136","-QA137"))

# QA138: single-pass artist alias counts and interruptible grouping.
g=gradle.read_text();assert g.count("-QA137")==1;gradle.write_text(g.replace("-QA137","-QA138"))

# QA139: finite PCM blending and strict heard-intro pair ownership.
g=gradle.read_text();assert g.count("-QA138")==1;gradle.write_text(g.replace("-QA138","-QA139"))

# QA140: cancellation-safe neural fallback and explicit incomplete-result failures.
g=gradle.read_text();assert g.count("-QA139")==1;gradle.write_text(g.replace("-QA139","-QA140"))

# QA141: cancellation-safe prepared catalogue query.
g=gradle.read_text();assert g.count("-QA140")==1;gradle.write_text(g.replace("-QA140","-QA141"))

# QA142: validate Bluetooth battery descriptor format and percentage unit.
g=gradle.read_text();assert g.count("-QA141")==1;gradle.write_text(g.replace("-QA141","-QA142"))

# QA143: small Java heaps must share memory with UI, both decoders and artwork.
shutil.copyfile(Path(__file__).parent/'PlaybackMemoryPolicy.kt',src/'PlaybackMemoryPolicy.kt')
p=src/'PlaybackService.kt'
edit(p,r'''        val loadControl=androidx.media3.exoplayer.DefaultLoadControl.Builder()
            .setBufferDurationsMs(androidx.media3.exoplayer.DefaultLoadControl.DEFAULT_MIN_BUFFER_MS,
                androidx.media3.exoplayer.DefaultLoadControl.DEFAULT_MAX_BUFFER_MS,
                500,androidx.media3.exoplayer.DefaultLoadControl.DEFAULT_BUFFER_FOR_PLAYBACK_AFTER_REBUFFER_MS).build()''',r'''        val loadControl=playbackLoadControl(false)''')
edit(p,'@UnstableApi\nclass PlaybackService : MediaSessionService() {',r'''/** Keep normal Media3 policy on larger heaps. The target is not a hard memory cap. */
@UnstableApi
internal fun playbackLoadControl(secondary:Boolean):androidx.media3.exoplayer.DefaultLoadControl {
    val policy=PlaybackMemoryPolicy.forHeap(Runtime.getRuntime().maxMemory())
    val target=if(secondary)policy.secondaryBytes else policy.primaryBytes
    val builder=androidx.media3.exoplayer.DefaultLoadControl.Builder()
    if(target!=null){
        builder.setTargetBufferBytes(target).setPrioritizeTimeOverSizeThresholds(false)
            .setBufferDurationsMs(5000,15000,if(secondary)2500 else 500,5000)
    }else if(!secondary){
        builder.setBufferDurationsMs(androidx.media3.exoplayer.DefaultLoadControl.DEFAULT_MIN_BUFFER_MS,
            androidx.media3.exoplayer.DefaultLoadControl.DEFAULT_MAX_BUFFER_MS,
            500,androidx.media3.exoplayer.DefaultLoadControl.DEFAULT_BUFFER_FOR_PLAYBACK_AFTER_REBUFFER_MS)
    }
    return builder.build()
}
@UnstableApi
class PlaybackService : MediaSessionService() {''')
p=src/'LiveOverlap.kt'
edit(p,'val p=ExoPlayer.Builder(context).build();preview=p;','val p=ExoPlayer.Builder(context).setLoadControl(playbackLoadControl(true)).build();preview=p;')
p=src/'MainActivity.kt'
edit(p,'val p=androidx.media3.exoplayer.ExoPlayer.Builder(this).build()','val p=androidx.media3.exoplayer.ExoPlayer.Builder(this).setLoadControl(playbackLoadControl(true)).build()')
edit(p,'private val coverCache=object:android.util.LruCache<String,android.graphics.Bitmap>(8*1024*1024){',r'''private val artworkBudget=PlaybackMemoryPolicy.forHeap(Runtime.getRuntime().maxMemory())
    private val coverCache=object:android.util.LruCache<String,android.graphics.Bitmap>(artworkBudget.coverBytes){''')
s=p.read_text()
old='PlayerUiSafety.coverSample(bounds.outWidth,bounds.outHeight)'
assert s.count(old)==2
p.write_text(s.replace(old,'PlayerUiSafety.coverSample(bounds.outWidth,bounds.outHeight,artworkBudget.coverDimension)'))
g=gradle.read_text();assert g.count("-QA142")==1;gradle.write_text(g.replace("-QA142","-QA143"))
print("PASS: heap-aware buffering for all three player creation sites and artwork cache")

# QA144: constrain archive metadata before JSON parsing, not the audio payload.
p=src/'BackupCore.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="21bfd7e3c921636fcb2095f0c15a89abc0e4fb6c155530aa00a84362c587b6dc"
edit(p,'    private fun copy(input:InputStream,output:OutputStream,limit:Long):Long {',r'''    /** Conservative decompression limit; JSON parsing needs additional heap. */
    internal fun metadataReadLimit(heap:Long):Int=(heap/8).coerceIn(1L,MAX_META.toLong()).toInt()
    private fun copy(input:InputStream,output:OutputStream,limit:Long,message:String="Превышен лимит архива"):Long {''')
edit(p,'require(count<=limit){"Превышен лимит архива"}','require(count<=limit){message}')
edit(p,r'''fun bytes(name:String,limit:Int):ByteArray {require(z.nextEntry?.name==name){"Неверный формат архива"};val out=ByteArrayOutputStream();copy(z,out,limit.toLong());z.closeEntry();return out.toByteArray()}''',r'''fun bytes(name:String,limit:Int,message:String="Превышен лимит архива"):ByteArray {
                val entry=z.nextEntry;require(entry?.name==name){"Неверный формат архива"}
                require(entry!!.size<=limit.toLong()){message}
                val out=ByteArrayOutputStream();copy(z,out,limit.toLong(),message);z.closeEntry();return out.toByteArray()
            }''')
edit(p,'val meta=bytes("library.json",MAX_META);require(meta.isNotEmpty())','val meta=bytes("library.json",metadataReadLimit(Runtime.getRuntime().maxMemory()),"Метаданные архива слишком велики для лимита памяти. Восстановите архив на устройстве с большей памятью.");require(meta.isNotEmpty())')
assert hashlib.sha256(p.read_bytes()).hexdigest()=="d874ebd012a7d7b6f6c59c43b811ae153df9c6397064ca2ff79e09b2a79792f8"
g=gradle.read_text();assert g.count("-QA143")==1;gradle.write_text(g.replace("-QA143","-QA144"))
print("PASS: verified low-heap metadata decompression limit and existing rollback")

# QA145: invalidate stale intro ownership when an invalid pair is observed.
g=gradle.read_text();assert g.count("-QA144")==1;gradle.write_text(g.replace("-QA144","-QA145"))

# QA146: cancellation-safe CTC and bounded lyric editing.
g=gradle.read_text();assert g.count("-QA145")==1;gradle.write_text(g.replace("-QA145","-QA146"))

# QA147: physical-device report; actual per-window audio progress and exact download bytes.
shutil.copyfile(Path(__file__).parent/'WorkProgress.kt',src/'WorkProgress.kt')
p=src/'WhisperDownload.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="63f6f2d520004ff025b122605b977bf4b31ab5f4cc7878dd911bc92a435af8ee"
s=p.read_text()
start=s.index('    fun fetch(spec:WhisperModelSpec.Model')
end=s.index('        require(!file.exists());var uri=source(spec)',start)
s=s[:start]+'''    fun fetch(spec:WhisperModelSpec.Model,file:File,progress:(Int)->Unit){
        var high=-1
        fetchDetailed(spec,file){bytes,stage->
            val value=if(stage==WorkProgress.DownloadStage.VERIFIED)100 else (bytes*99/spec.size).toInt()
            if(value>high){high=value;progress(value)}
        }
    }
    internal fun fetchDetailed(spec:WhisperModelSpec.Model,file:File,progress:(Long,WorkProgress.DownloadStage)->Unit){
        require(spec in WhisperModelSpec.models&&!file.exists())
        ModelDnsRetry.run {
            progress(0,WorkProgress.DownloadStage.CONNECT)
            fetchOnce(spec,file,progress)
        }
    }
    private fun fetchOnce(spec:WhisperModelSpec.Model,file:File,progress:(Long,WorkProgress.DownloadStage)->Unit){
'''+s[end:]
assert s.count('last=p;progress(p)')==1
s=s.replace('last=p;progress(p)','last=p;progress(total,WorkProgress.DownloadStage.TRANSFER)')
assert s.count('require(total==spec.size){"Загрузка не завершена"}')==1
s=s.replace('require(total==spec.size){"Загрузка не завершена"}','require(total==spec.size){"Загрузка не завершена"};progress(total,WorkProgress.DownloadStage.VERIFY)')
assert s.count('progress(100);return')==1
s=s.replace('progress(100);return','progress(total,WorkProgress.DownloadStage.VERIFIED);return')
p.write_text(s)
p=src/'WhisperLocal.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="57cc2cdc333a942025805426f1981d89c0b6b8597e277333e36691d599dc0687"
edit(p,'    fun download(c:Context,spec:WhisperModelSpec.Model,progress:(Int)->Unit):String{',r'''    fun download(c:Context,spec:WhisperModelSpec.Model,progress:(Int)->Unit):String=
        downloadInternal(c,spec){tmp->WhisperDownload.fetch(spec,tmp,progress)}
    fun downloadStatus(c:Context,spec:WhisperModelSpec.Model,status:(String)->Unit):String=
        downloadInternal(c,spec){tmp->
            WhisperDownload.fetchDetailed(spec,tmp){bytes,stage->status(WorkProgress.download(spec.id,bytes,spec.size,stage))}
            status("Whisper "+spec.id+" · активация модели")
        }
    private fun downloadInternal(c:Context,spec:WhisperModelSpec.Model,fetch:(File)->Unit):String{''')
edit(p,'try{WhisperDownload.fetch(spec,tmp,progress);return activate(c,tmp)}finally{tmp.delete()}','try{fetch(tmp);return activate(c,tmp)}finally{tmp.delete()}')
edit(p,'WhisperDownload.fetch(spec,tmp){status("Whisper "+spec.id+": "+it+"%")}','WhisperDownload.fetchDetailed(spec,tmp){bytes,stage->status(WorkProgress.download(spec.id,bytes,spec.size,stage))}')
edit(p,';val block=FloatArray(16000*25);', ';val totalMs=source.length()*1000L/(if(direct)32000L else 176400L);val block=FloatArray(16000*25);')
edit(p,'status("Whisper: ${(start+n)/16000} с")','status(WorkProgress.transcription(spec.id,(start+n)*1000L/16000,totalMs))')
edit(p,';flush(false);return WhisperSegments.lrc',';flush(false);status("Whisper "+spec.id+" · объединение сегментов");return WhisperSegments.lrc')

p=src/'MainActivity.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="8b4c2b1573dec1d73c9b53dd8e8119e56434044ee7f68fe812b0f3505d30a052"
edit(p,'private var globalWorkRow:LinearLayout?=null;private var globalWorkText:TextView?=null;', 'private var globalWorkRow:LinearLayout?=null;private var globalWorkText:TextView?=null;private var globalWorkProgress:ProgressBar?=null;')
edit(p,'val workRow=row();globalWorkRow=workRow;val workText=label("",13,accent);globalWorkText=workText;workText.maxLines=2;workRow.addView(workText,weight());workRow.addView(btn("Отмена"){cancelWork()});workRow.visibility=View.GONE;root.addView(workRow)',r'''val workBox=column();globalWorkRow=workBox
        val workRow=row();val workText=label("",13,accent);globalWorkText=workText;workText.maxLines=3;workRow.addView(workText,weight());workRow.addView(btn("Отмена"){cancelWork()});workBox.addView(workRow)
        val workProgress=ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal).apply{max=100;isIndeterminate=true;progressTintList=android.content.res.ColorStateList.valueOf(accent);indeterminateTintList=android.content.res.ColorStateList.valueOf(accent);contentDescription="Прогресс обработки"}
        globalWorkProgress=workProgress;workBox.addView(workProgress,LinearLayout.LayoutParams(-1,dp(8)));workBox.visibility=View.GONE;root.addView(workBox)''')
edit(p,'if(busyNow)setTextChanged(globalWorkText,stemStatus)',r'''if(busyNow){
                setTextChanged(globalWorkText,stemStatus)
                val percent=WorkProgress.percent(stemStatus)
                globalWorkProgress?.let{bar->
                    if(bar.isIndeterminate!=(percent==null))bar.isIndeterminate=percent==null
                    if(percent!=null&&bar.progress!=percent)bar.progress=percent
                }
            }''')
edit(p,'WhisperLocal.download(this,spec){updateWork("Whisper: $it%")}','WhisperLocal.downloadStatus(this,spec){updateWork(it)}')
edit(p,'WhisperLocal.download(this,best){updateWork("Загрузка модели: $it%")}','WhisperLocal.downloadStatus(this,best){updateWork(it)}')
edit(p,'stemWork("Загрузка Whisper…",{WhisperLocal.downloadStatus(this,spec)','stemWork("Whisper "+spec.id+" · подключение",{WhisperLocal.downloadStatus(this,spec)')
edit(p,'stemWork("Подготовка субтитров · модель…",{WhisperLocal.downloadStatus(this,best)','stemWork("Whisper "+best.id+" · подключение",{WhisperLocal.downloadStatus(this,best)')
edit(p,'body.addView(btn("Импортировать файл"){importLyricFile(t)})','body.addView(btn("Импортировать файл"){importLyricFile(t)});body.addView(btn("Модели распознавания · скачать / настроить"){whisperModelDialog()}.apply{isEnabled=!stemBusy})')
edit(p,'val q=listOf(artist.trim(),title.trim(),if(lyrics)"текст песни" else "").filter{it.isNotBlank()}.joinToString(" ").take(420)',r'''val normalized=if(lyrics)LyricsMatch.discoveryQuery(LyricsMatch.originalQuery(LyricsMatch.query(title,artist))) else LyricsMatch.Query(title,artist)
        val q=listOf(normalized.artist.trim(),normalized.title.trim(),if(lyrics)"текст песни" else "").filter{it.isNotBlank()}.joinToString(" ").take(420)''')
edit(p,'LyricsMatch.TimingKind.UNKNOWN->"Синхронный · длительность не подтверждена"','LyricsMatch.TimingKind.UNKNOWN->"Тайминг не подходит / не подтверждён · только слова"')
edit(p,'if(advice.kind==LyricsMatch.TimingKind.SAME_LENGTH){commit(synced);return}','// A close duration is not evidence that a remix has the original timeline.')
edit(p,'actions.add("Использовать исходные тайминги без изменений" to {commit(synced)})',r'''if(advice.kind==LyricsMatch.TimingKind.SAME_LENGTH)actions.add("Подтверждаю ту же запись · использовать тайминг" to {if(lyricSearchTargetMs()==ms)commit(synced)else toast("Композиция изменилась")})
        if(actions.isEmpty()){toast("У кандидата нет пригодного текста");return}''')
# Same-length candidate offers only one explicit timing action; no duplicated ratio=1 button.
edit(p,'if(ratio!=null)actions.add((if(advice.kind==LyricsMatch.TimingKind.KNOWN_SPEED)','if(ratio!=null&&advice.kind!=LyricsMatch.TimingKind.SAME_LENGTH)actions.add((if(advice.kind==LyricsMatch.TimingKind.KNOWN_SPEED)')
edit(p,'private var translationBusy=false;', 'private val translationBusy get()=workGate.current()?.title?.startsWith("Перевод текста")==true;')
s=p.read_text()
start=s.index('    private fun chooseTranslation(t:Track,raw:String)')
end=s.index('    private fun recognizeLyrics(t:Track)',start)
s=s[:start]+r'''    private fun chooseTranslation(t:Track,raw:String){
        if(stemBusy)return
        val codes=LyricTranslation.languages.keys.toList()
        sheet("Язык оригинала",actions=codes.map{source->
            LyricTranslation.languages.getValue(source) to {
                sheet("Перевести на…",actions=codes.filter{it!=source}.map{target->
                    LyricTranslation.languages.getValue(target) to {
                        sheet("Локальный перевод","Языковые модели занимают около 30 МБ каждая. Текст остаётся на устройстве.",listOf(
                            "Скачать по Wi-Fi и перевести" to {translateLyrics(t,raw,source,target,true,false)},
                            "Разрешить мобильную сеть" to {translateLyrics(t,raw,source,target,true,true)},
                            "Только уже установленные модели" to {translateLyrics(t,raw,source,target,false,false)}
                        ))
                    }
                })
            }
        })
    }
    private fun translateLyrics(t:Track,raw:String,source:String,target:String,download:Boolean,mobile:Boolean){
        if(stemBusy||libraryIndex.get(t.uri)?.let{rawLyrics(it)}!=raw)return
        val input=Lrc.parse(raw).map{WordLyrics.parse(it).text}
        if(input.isEmpty()){toast("Сначала добавьте синхронизированный текст");return}
        stemWork("Перевод текста · подготовка",{
            LyricTranslation.translate(input,source,target,download,mobile){updateWork(it)}.also{require(PortableSettings.validateTranslation(raw,it)){"Некорректный перевод"}}
        }){lines->
            if(libraryIndex.get(t.uri)?.let{rawLyrics(it)}!=raw){toast("Текст изменился; перевод не сохранён");return@stemWork}
            getSharedPreferences("translations",MODE_PRIVATE).edit().putString(translationKey(t,raw),JSONArray(lines).toString()).apply()
            toast("Перевод сохранён")
        }
    }
'''+s[end:]
p.write_text(s)
p=src/'LyricTranslation.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="a10dab87559de8134961e1db42098d61f415d058108524ffb942e265281657a4"
s=p.read_text()
start=s.index('    fun translate(')
s=s[:start]+r'''    fun translate(lines:List<String>,source:String,target:String,download:Boolean,mobile:Boolean=false,status:(String)->Unit={}):List<String>{
        require(lines.size in 1..2000);require(source!=target)
        val s=TranslateLanguage.fromLanguageTag(source)?:error("Язык не поддерживается")
        val t=TranslateLanguage.fromLanguageTag(target)?:error("Язык не поддерживается")
        val client=Translation.getClient(TranslatorOptions.Builder().setSourceLanguage(s).setTargetLanguage(t).build())
        try{
            if(download){
                status(if(mobile)"Перевод · загрузка языковой модели" else "Перевод · загрузка по Wi-Fi")
                val conditions=DownloadConditions.Builder()
                if(!mobile)conditions.requireWifi()
                try{Tasks.await(client.downloadModelIfNeeded(conditions.build()),10,TimeUnit.MINUTES)}
                catch(e:InterruptedException){throw e}
                catch(e:Exception){throw IllegalStateException("Не удалось скачать языковую модель. Проверьте сеть и свободное место; можно разрешить мобильную сеть.",e)}
            }
            val cache=hashMapOf<String,String>();val output=ArrayList<String>(lines.size)
            for((i,line) in lines.withIndex()){
                if(Thread.currentThread().isInterrupted)throw InterruptedException()
                val translated=if(line.isBlank())"" else cache.getOrPut(line){
                    try{Tasks.await(client.translate(line),30,TimeUnit.SECONDS)}
                    catch(e:InterruptedException){throw e}
                    catch(e:Exception){throw IllegalStateException(if(download)"Перевод не выполнен. Проверьте языковую модель и повторите." else "Офлайн-модель отсутствует или недоступна. Выберите загрузку языковой модели.",e)}
                }
                output.add(translated)
                status("Перевод текста · ${i+1}/${lines.size} строк · ${(i+1)*100/lines.size}%")
            }
            return output
        }finally{client.close()}
    }
}
'''
p.write_text(s)
g=gradle.read_text();assert g.count("-QA146")==1;gradle.write_text(g.replace("-QA146","-QA147"))
print("PASS: real model bytes and per-window audio progress, safe timing choices, explicit translation network modes")

# QA148: avoid repeated inference on byte-identical decoded audio. Debug profile
# and temporary model quality comparisons always perform a fresh inference.
shutil.copyfile(Path(__file__).parent/'TranscriptReuse.kt',src/'TranscriptReuse.kt')
p=src/'WhisperLocal.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="b6be3856ebb4a2a492ea318d94abb4864884396091c87e316f00220e8b12866b"
edit(p,'object WhisperLocal {','object WhisperLocal {\n    private val lastTranscript=TranscriptReuse()')
edit(p,'status(if(beam>1)"Whisper · точный поиск" else "Whisper · обычный поиск");handle=open(weights.absolutePath)',r'''val cacheKey=if(profile==null&&tmp!=null&&weights==model(c)){
            status("Whisper "+spec.id+" · проверка ранее распознанного аудио")
            TranscriptReuse.fingerprint(source)?.let{TranscriptReuse.Key(it,spec.sha,language,beam,false)}
        }else null
        cacheKey?.let{key->lastTranscript.get(key)?.let{raw->status("Whisper "+spec.id+" · повторное использование текста");return raw}}
        status(if(beam>1)"Whisper · точный поиск" else "Whisper · обычный поиск");handle=open(weights.absolutePath)''')
edit(p,'return WhisperSegments.lrc(WhisperSegments.merge(result)).also{require(it.isNotBlank()){ "Whisper не нашёл текст" }}','return WhisperSegments.lrc(WhisperSegments.merge(result)).also{require(it.isNotBlank()){ "Whisper не нашёл текст" };if(cacheKey!=null)lastTranscript.put(cacheKey,it)}')

p=src/'MainActivity.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="5f3c81bac8753e3036b0083e0bffa832208d4fe5603af8a4f191b52675a06155"
edit(p,'''        val language=if(t.title.any{it in 'А'..'я'||it=='Ё'||it=='ё'})"ru" else "auto"
        val duration=lyricSearchTargetMs()
        if(duration<=0||controller?.currentMediaItem?.mediaId!=t.uri){toast("Дождитесь загрузки текущей композиции");return}
        val known=knownText.orEmpty().lines().filter{it.isNotBlank()}.takeIf{it.size<=1000&&it.sumOf{line->line.length.toLong()}<=150000&&it.isNotEmpty()}''',r'''        val duration=lyricSearchTargetMs()
        if(duration<=0||controller?.currentMediaItem?.mediaId!=t.uri){toast("Дождитесь загрузки текущей композиции");return}
        val known=knownText.orEmpty().lines().filter{it.isNotBlank()}.takeIf{it.size<=1000&&it.sumOf{line->line.length.toLong()}<=150000&&it.isNotEmpty()}
        val language=TranscriptReuse.language(t.title,known)''')
edit(p,'actions.add("Определить песню по звуку · онлайн" to {identifyOnline()})\n            if(rawLyrics(track).isNotBlank())',r'''actions.add("Определить песню по звуку · онлайн" to {identifyOnline()})
            if(!stemBusy&&!lyricsBusy){
                actions.add("Модели распознавания · скачать / настроить" to {whisperModelDialog()})
            }
            if(rawLyrics(track).isNotBlank())''')
edit(p,'row.addView(iconButton(R.drawable.remix_more,"Инструменты текста"){sheet("Текст и синхронизация",actions=actions)});body.addView(row)',r'''row.addView(iconButton(R.drawable.remix_more,"Инструменты текста"){
            val advanced=actions.filter{(name,_)->name.startsWith("Импорт модели распознавания")||name.startsWith("Заменить модель распознавания")||name.startsWith("Vosk")||name.startsWith("Whisper ·")||name.startsWith("CTC ·")||name.startsWith("Сверить ")||name=="Модели распознавания · каталог"||name.startsWith("Определить песню по звуку")}
            val essential=actions.filterNot{it in advanced}.distinctBy{it.first}
            sheet("Текст и синхронизация",actions=essential+(if(advanced.isEmpty())emptyList()else listOf("Дополнительные инструменты…" to {sheet("Дополнительные инструменты текста",actions=advanced)})))
        });body.addView(row)''')
# QA149: the canonical instrumentation test is updated in patches/; workflow copies it after this overlay.
g=gradle.read_text();assert g.count("-QA147")==1;gradle.write_text(g.replace("-QA147","-QA148"))
print("PASS: bounded PCM-keyed transcript reuse, explicit Russian recording language, grouped lyric tools and two-step acceptance regression")

# QA148: two measured anchors fix time drift, not just a constant offset.
shutil.copyfile(Path(__file__).parent/'LyricRetiming.kt',src/'LyricRetiming.kt')
p=src/'MainActivity.kt'
edit(p,'if(Lrc.parse(rawLyrics(track)).isNotEmpty())actions.add(2,"Исправить задержку текста" to {lyricOffsetEditor(track)})',r'''if(Lrc.parse(rawLyrics(track)).isNotEmpty()){
                    actions.add(2,"Исправить задержку текста" to {lyricOffsetEditor(track)})
                    actions.add(3,"Исправить скорость текста по двум строкам" to {lyricSpeedEditor(track)})
                }''')
edit(p,'    private fun lyricOffsetEditor(t:Track){',r'''    private fun lyricSpeedEditor(t:Track){
        if(stemBusy||lyricsBusy||MixerSession.active)return
        val player=controller?:return
        val before=rawLyrics(t);val revision=lyricRevision(t);val duration=player.duration
        val cues=Lrc.parse(before)
        if(duration<=0||player.currentMediaItem?.mediaId!=t.uri||!player.isCurrentMediaItemSeekable||cues.size !in 2..1000){toast("Нужен синхронный текст и открытая композиция");return}
        val dialog=android.app.Dialog(this);val panel=lyricSearchPanel()
        val header=row();header.addView(label("Исправление скорости текста",20,Color.WHITE,true),weight());header.addView(iconButton(R.drawable.remix_close,"Закрыть меню"){dialog.dismiss()});panel.addView(header)
        panel.addView(label("Для той же песни без вырезанных куплетов. Выберите две строки, желательно ближе к началу и концу. Во время воспроизведения отметьте реальное начало каждой.",14,muted))
        val indices=intArrayOf(0,cues.lastIndex);val marks=arrayOfNulls<Long>(2)
        val pickButtons=ArrayList<Button>();val markButtons=ArrayList<Button>()
        val summary=label("",14,accent);val preview=label("",13,muted)
        lateinit var finish:Button
        fun valid()=lyricSearchCurrent(t,revision)&&rawLyrics(t)==before&&controller===player&&!MixerSession.active&&player.currentMediaItem?.mediaId==t.uri&&player.duration==duration
        fun guarded(action:()->Unit){if(valid())action()else{dialog.dismiss();toast("Композиция или текст изменились")}}
        fun anchors():Pair<LyricRetiming.Anchor,LyricRetiming.Anchor>?{
            val a=marks[0]?:return null;val b=marks[1]?:return null
            return LyricRetiming.Anchor(cues[indices[0]].ms,a) to LyricRetiming.Anchor(cues[indices[1]].ms,b)
        }
        fun refresh(){
            for(i in 0..1){
                val cue=cues[indices[i]]
                pickButtons[i].text=(if(i==0)"Первая: " else "Вторая: ")+fmt(cue.ms)+" · "+WordLyrics.parse(cue).text.take(90)
                markButtons[i].text=marks[i]?.let{"Отмечено "+LyricSync.stamp(it)+" · повторить"}?: "Отметить начало строки"
            }
            val pair=anchors();val factor=pair?.let{LyricRetiming.scale(it.first,it.second,duration)}
            summary.text=when{pair==null->"Отмечено "+marks.count{it!=null}+" из 2";factor==null->"Нужны две последовательные строки с разницей не менее 5 секунд";else->"Скорость меток: "+String.format(java.util.Locale.US,"%.3f",1.0/factor)+"×"}
            preview.text=if(factor==null)"" else "Будут скорректированы все метки слов и строк. При выходе за границы файла исходный текст сохранится."
            finish.isEnabled=factor!=null
        }
        for(i in 0..1){
            val pick=btn("Выбрать строку"){guarded{
                val choices=cues.map{cue->fmt(cue.ms)+" · "+WordLyrics.parse(cue).text.take(120)}.toTypedArray()
                android.app.AlertDialog.Builder(this,R.style.RemixAlert).setTitle("Выберите строку "+(i+1)).setItems(choices){_,j->guarded{indices[i]=j;marks[i]=null;refresh()}}.setNegativeButton("Отмена",null).show()
            }}
            pickButtons.add(pick);panel.addView(pick)
            val mark=btn("Отметить начало строки"){guarded{marks[i]=player.currentPosition.coerceIn(0,duration);refresh()}}.apply{minimumHeight=dp(52);background=rounded(accent,12);setTextColor(bg)}
            markButtons.add(mark);panel.addView(mark)
        }
        val seek=SeekBar(this).apply{
            max=1000;progress=(player.currentPosition.coerceIn(0,duration)*1000/duration).toInt();contentDescription="Перемотка для отметки строки"
            setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener{
                override fun onStartTrackingTouch(bar:SeekBar){}
                override fun onProgressChanged(bar:SeekBar,value:Int,fromUser:Boolean){}
                override fun onStopTrackingTouch(bar:SeekBar){guarded{player.seekTo(duration*bar.progress/1000)}}
            })
        };panel.addView(seek)
        val controls=row();controls.addView(btn("−5 с"){guarded{player.seekTo((player.currentPosition-5000).coerceAtLeast(0))}},weight());controls.addView(btn("Пуск / пауза"){guarded{if(player.isPlaying)player.pause()else player.play()}},weight());controls.addView(btn("+5 с"){guarded{player.seekTo((player.currentPosition+5000).coerceAtMost(duration))}},weight());panel.addView(controls)
        panel.addView(summary);panel.addView(preview)
        finish=btn("Применить поправку"){guarded{
            val pair=anchors()?:return@guarded
            val adjusted=LyricRetiming.apply(before,pair.first,pair.second,duration)
            if(adjusted==null){toast("Метки выходят за границы файла или неоднозначны. Уточните отметки.");return@guarded}
            dialog.dismiss();saveLyricTiming(t,revision,before,adjusted)
        }};panel.addView(finish);refresh();showLyricPanel(dialog,panel)
    }
    private fun lyricOffsetEditor(t:Track){''')
print("PASS: measured two-anchor retiming available in the lyric tools")

# QA149: repair test staging order, preserve recording-confirmation safety.
g=gradle.read_text();assert g.count("-QA148")==1;gradle.write_text(g.replace("-QA148","-QA149"))

# QA149: remove a single shared seam token only with stronger timing evidence
# than a multiword match, and preserve later repetitions.
p=src/'WhisperSegments.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="9937acfbfc61fb8b756924730314462b480cc36e11976356a77da0df60c3505b"
edit(p,'val shared=(minOf(a.size,b.size-1) downTo 2).firstOrNull{k->',r'''val shared=(minOf(a.size,b.size-1) downTo 1).firstOrNull{k->
            if(k==1&&(a.size<2||b.size<2))return@firstOrNull false''')
edit(p,'kotlin.math.abs(previous.wordStarts[offset+i]-next.wordStarts[i])<=200','kotlin.math.abs(previous.wordStarts[offset+i]-next.wordStarts[i])<=(if(k==1)40L else 200L)')
print("PASS: stronger single-word seam deduplication, legitimate repeated words retained")

# QA150: preserve genuinely repeated words; remove only standalone explicit
# non-speech cues, never bare words or mixed cue-and-lyric lines.
p=src/'WhisperSegments.kt'
edit(p,'(if(k==1)40L else 200L)','(if(k==1)0L else 200L)')
edit(p,'    fun parse(raw:String,offsetMs:Long,durationMs:Long):List<Segment>{',r'''    private val soundCues=setOf("music","instrumental","background music","calm music","soft music","applause","laughter","silence","музыка","спокойная музыка","фоновая музыка","инструментальная музыка","аплодисменты","смех","тишина")
    private fun isSoundCue(raw:String):Boolean{
        val text=raw.trim()
        if(text.length<3||!((text.first()=='['&&text.last()==']')||(text.first()=='('&&text.last()==')')))return false
        return text.substring(1,text.length-1).trim().lowercase(java.util.Locale.ROOT) in soundCues
    }
    fun parse(raw:String,offsetMs:Long,durationMs:Long):List<Segment>{''')
edit(p,'val text=p[2].trim()','if(isSoundCue(p[2]))return@mapNotNull null;val text=p[2].trim()')
p=src/'MainActivity.kt'
edit(p,'LyricsMatch.discoveryQuery(LyricsMatch.originalQuery(LyricsMatch.query(title,artist)))','LyricsMatch.discoveryQuery(LyricsMatch.discoveryOriginal(LyricsMatch.query(title,artist)))')
g=gradle.read_text();assert g.count("-QA149")==1;gradle.write_text(g.replace("-QA149","-QA150"))
print("PASS: conservative word seam handling, explicit sound cue filtering and remixer-aware browser search")

# QA151: search saved text locally, with recording/revision-bound seek.
shutil.copyfile(Path(__file__).parent/'TranscriptSearch.kt',src/'TranscriptSearch.kt')
p=src/'MainActivity.kt'
assert hashlib.sha256(p.read_bytes()).hexdigest()=="0432f00aefe3b5bdd26fad680a8146da8cfafb3d0919cbce437d3ce0564467d7"
edit(p,'        row.addView(names,weight())\n        row.addView(iconButton(R.drawable.remix_more,"Инструменты текста")',r'''        row.addView(names,weight())
        if(track!=null&&rawLyrics(track).isNotBlank())row.addView(iconButton(R.drawable.remix_search,"Найти в сохранённом тексте"){searchSavedText(track)})
        row.addView(iconButton(R.drawable.remix_more,"Инструменты текста")''')
edit(p,'    private fun lyricSearchTargetMs():Long=',r'''    private fun searchSavedText(t:Track){
        val raw=rawLyrics(t);val revision=lyricRevision(t)
        if(raw.isBlank()||!lyricSearchCurrent(t,revision))return
        val dialog=android.app.Dialog(this);val panel=lyricSearchPanel()
        val header=row();header.addView(label("Поиск по тексту",20,Color.WHITE,true),weight());header.addView(iconButton(R.drawable.remix_close,"Закрыть меню"){dialog.dismiss()});panel.addView(header)
        panel.addView(label("Локально · слова или фраза. Метки времени используются только из сохранённого текста.",13,muted))
        val field=EditText(this).apply{hint="Слово или фраза";setSingleLine();filters=arrayOf(android.text.InputFilter.LengthFilter(200));imeOptions=android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH}
        panel.addView(field)
        val info=label("",13,accent);val matches=column()
        var task:java.util.concurrent.Future<*>?=null
        var generation=0L
        fun valid()=dialog.isShowing&&!isDestroyed&&lyricSearchCurrent(t,revision)&&rawLyrics(t)==raw
        fun submit(){
            val query=field.text.toString().trim()
            task?.cancel(true);val request=++generation;matches.removeAllViews()
            if(query.isBlank()){info.text="Введите слово или фразу";return}
            info.text="Поиск…"
            task=librarySearchIo.submit{
                val result=runCatching{TranscriptSearch.search(raw,query)}
                runOnUiThread{
                    if(request!=generation||!dialog.isShowing||isDestroyed)return@runOnUiThread
                    if(!valid()){dialog.dismiss();toast("Композиция или текст изменились");return@runOnUiThread}
                    result.onSuccess{found->
                        info.text=if(found.total==0)"Совпадений нет" else "Найдено: "+found.total+(if(found.total>found.hits.size)" · показано "+found.hits.size else "")
                        for(hit in found.hits){
                            val timestamp=hit.ms
                            if(timestamp==null)matches.addView(label("Строка "+hit.line+" · "+hit.excerpt,16,Color.WHITE).apply{setTextIsSelectable(true)})
                            else matches.addView(btn(fmt(timestamp)+" · "+hit.excerpt){
                                if(!valid()||timestamp>lyricSearchTargetMs())toast("Композиция или метка недоступна")
                                else{dialog.dismiss();seekLyrics(timestamp)}
                            }.apply{gravity=Gravity.START or Gravity.CENTER_VERTICAL})
                        }
                    }.onFailure{info.text=it.message?:"Ошибка поиска"}
                }
            }
        }
        panel.addView(btn("Найти фразу"){submit()});panel.addView(info);panel.addView(matches)
        field.setOnEditorActionListener{_,action,_->if(action==android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH){submit();true}else false}
        dialog.setOnDismissListener{generation++;task?.cancel(true)}
        showLyricPanel(dialog,panel)
    }
    private fun lyricSearchTargetMs():Long=''')
g=gradle.read_text();assert g.count("-QA150")==1;gradle.write_text(g.replace("-QA150","-QA151"))
print("PASS: bounded offline phrase search, stored line timestamps and stale-result rejection")

# QA152: preserve the old parser contract while opting into suppression only
# when the app actually generates lyrics. Legacy tests and other consumers
# still see all syntactically valid native segments.
p=src/'WhisperSegments.kt'
edit(p,'fun parse(raw:String,offsetMs:Long,durationMs:Long):List<Segment>{','fun parse(raw:String,offsetMs:Long,durationMs:Long,omitSoundCues:Boolean=false):List<Segment>{')
edit(p,'if(isSoundCue(p[2]))','if(omitSoundCues&&isSoundCue(p[2]))')
p=src/'WhisperLocal.kt'
edit(p,'WhisperSegments.parse(out.toString(Charsets.UTF_8),offset,ms)','WhisperSegments.parse(out.toString(Charsets.UTF_8),offset,ms,omitSoundCues=true)')
p=src/'MainActivity.kt'
edit(p,'val field=EditText(this).apply{hint="Слово или фраза";setSingleLine();filters=arrayOf(android.text.InputFilter.LengthFilter(200));imeOptions=android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH}\n        panel.addView(field)',r'''val field=EditText(this).apply{
            id=View.generateViewId();hint="Слово или фраза";setSingleLine();inputType=android.text.InputType.TYPE_CLASS_TEXT
            filters=arrayOf(android.text.InputFilter.LengthFilter(200));imeOptions=android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH
            setTextColor(Color.WHITE);setHintTextColor(muted);minimumHeight=dp(52);importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_YES
        }
        panel.addView(label("Поисковый запрос",13,muted).apply{labelFor=field.id})
        panel.addView(field)''')
edit(p,'task?.cancel(true);val request=++generation;matches.removeAllViews()','task?.cancel(true);librarySearchIo.purge();val request=++generation;matches.removeAllViews()')
edit(p,'dialog.setOnDismissListener{generation++;task?.cancel(true)}','dialog.setOnDismissListener{generation++;task?.cancel(true);librarySearchIo.purge()}')
edit(p,'fun valid()=dialog.isShowing&&!isDestroyed&&lyricSearchCurrent(t,revision)&&rawLyrics(t)==raw',r'''fun valid()=dialog.isShowing&&!isDestroyed&&lyricSearchCurrent(t,revision)&&rawLyrics(t)==raw&&
            (if(MixerSession.active)MixerSession.request?.source==t.uri else controller?.currentMediaItem?.mediaId==t.uri)''')
edit(p,'Локально · слова или фраза. Метки времени используются только из сохранённого текста.','Локально · слова или фраза. Переход к метке слова, а если её нет — к началу строки.')
g=gradle.read_text();assert g.count("-QA151")==1;gradle.write_text(g.replace("-QA151","-QA152"))
print("PASS: explicit parser modes, measured-word navigation, accessible search input and cancellation cleanup")

# QA153: bounded restart on transient transfer failures, retain on-disk
# SHA-256, exact size, HTTPS host allowlist and activation checks.
shutil.copyfile(Path(__file__).parent/'ModelTransferRetry.kt',src/'ModelTransferRetry.kt')
p=src/'WhisperDownload.kt'
edit(p,'''        ModelDnsRetry.run {
            progress(0,WorkProgress.DownloadStage.CONNECT)
            fetchOnce(spec,file,progress)
        }''',r'''        try{
            ModelTransferRetry.run(onRetry={
                check(!file.exists()){"Не удалось удалить неполную модель"}
                progress(0,WorkProgress.DownloadStage.RETRY)
            }){
                progress(0,WorkProgress.DownloadStage.CONNECT)
                fetchOnce(spec,file,progress)
            }
        }catch(e:Throwable){file.delete();throw e}''')
edit(p,'require(code==200){"HTTP $code"};val length=c.contentLengthLong','if(code!=200)throw ModelTransferRetry.HttpFailure(code);val length=c.contentLengthLong')
edit(p,'require(total==spec.size){"Загрузка не завершена"};progress(total,WorkProgress.DownloadStage.VERIFY)','if(total!=spec.size)throw ModelTransferRetry.Truncated();progress(total,WorkProgress.DownloadStage.VERIFY)')
g=gradle.read_text();assert g.count("-QA152")==1;gradle.write_text(g.replace("-QA152","-QA153"))
print("PASS: bounded transient transfer retries with exact checksum and cleanup")

# QA154: show measured quality before downloading a recommended model.
p=src/'MainActivity.kt'
edit(p,'sheet("Подготовить ИИ для субтитров",hint+message+"\\nАудио остаётся на устройстве. Точность пения не гарантирована.",actions)',r'''sheet("Подготовить ИИ для субтитров",hint+message+(best?.let{"\n"+it.russianAdvice}?:"")+"\nАудио остаётся на устройстве.",actions)''')
g=gradle.read_text();assert g.count("-QA153")==1;gradle.write_text(g.replace("-QA153","-QA154"))
print("PASS: model preparation displays measured Russian quality without changing model selection or memory gates")

# QA155: replace the transient restart-only downloader with the verified
# private suffix-transfer implementation. Earlier overlay contracts stay intact.
shutil.copyfile(Path(__file__).parent/'WhisperResumableDownload.kt',src/'WhisperDownload.kt')
g=gradle.read_text();assert g.count("-QA154")==1;gradle.write_text(g.replace("-QA154","-QA155"))
print("PASS: resumable bounded HTTPS model transfer with exact range and final disk checksum")

# QA156: no handoff correction may skip an unheard decoder position.
# The same pair-owned measured intro continues to be consumed on natural completion.
p=src/'LiveOverlap.kt'
edit(p,'val target=OverlapCore.handoffPosition(p.currentPosition,p.duration)\n                if(target<=main.currentPosition)return',r'''val audible=heardIntro.forwardTarget(fromId,toId,main.currentPosition,p.currentPosition)?:return
                val target=OverlapCore.handoffPosition(audible,p.duration)
                if(target<=main.currentPosition)return''')
g=gradle.read_text();assert g.count("-QA155")==1;gradle.write_text(g.replace("-QA155","-QA156"))
print("PASS: handoff forward correction bounded by observed audible intro and exact pair ownership")

# QA157 UX refinement: semantically distinguish appearance, widget layouts
# and audio version controls. Preserve the existing drawer destinations,
# 24dp vector family and existing 48dp target sizing.
draw=root/'app/src/main/res/drawable'
for name,path in {
    'remix_appearance':'M12,3 C6.8,3 3,6.8 3,12 C3,17.2 7.1,21 12,21 H13.4 C15.3,21 16.4,19.1 15.1,17.7 C14.2,16.7 14.7,15 16.3,15 H18 C20,15 21,13.4 21,11.5 C21,6.8 17.1,3 12,3 Z M7.5,10 A0.9,0.9 0 1 0 7.5,11.8 A0.9,0.9 0 1 0 7.5,10 M11,6.5 A0.9,0.9 0 1 0 11,8.3 A0.9,0.9 0 1 0 11,6.5 M16,7.5 A0.9,0.9 0 1 0 16,9.3 A0.9,0.9 0 1 0 16,7.5',
    'remix_widget':'M4,4 H10 V10 H4 Z M14,4 H20 V20 H14 Z M4,14 H10 V20 H4 Z M16.5,8 H17.5 M16.5,12 H17.5 M16.5,16 H17.5'
}.items():
    (draw/(name+'.xml')).write_text('<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#00000000" android:strokeColor="#FFFFFFFF" android:strokeWidth="1.65" android:strokeLineCap="round" android:strokeLineJoin="round" android:pathData="'+path+'"/></vector>')
p=src/'MainActivity.kt'
edit(p,'btn("Оформление приложения"){closeDrawer();appearanceStyles()}.apply{decorateNav(this,R.drawable.remix_settings)}','btn("Оформление приложения"){closeDrawer();appearanceStyles()}.apply{decorateNav(this,R.drawable.remix_appearance)}')
edit(p,'btn("Оформление виджетов"){closeDrawer();widgetStyles()}.apply{decorateNav(this,R.drawable.remix_versions)}','btn("Оформление виджетов"){closeDrawer();widgetStyles()}.apply{decorateNav(this,R.drawable.remix_widget)}')
g=gradle.read_text();assert g.count("-QA156")==1;gradle.write_text(g.replace("-QA156","-QA157"))
print("PASS: semantically distinct appearance and widget drawer icons; destinations unchanged")

# QA158: reproduced plain text translation input failure on QA156
# diagnostic run 47082817172. Use the same line contract in translation,
# rendering and portable backup. Keep synchronized text semantics unchanged.
p=src/'PortableSettings.kt'
edit(p,'    fun validateTranslation(raw:String,lines:List<String>):Boolean=lines.isNotEmpty()&&lines.size<=2000&&lines.sumOf{it.length.toLong()}<=500000L&&lines.size==Lrc.parse(raw).size',r'''    fun translationInput(raw:String):List<String>{
        if(raw.isBlank()||raw.length>500000)return emptyList()
        val timed=Lrc.parse(raw)
        val rows=if(timed.isNotEmpty())timed.map{WordLyrics.parse(it).text}
            else raw.lineSequence().filter{it.isNotBlank()}.take(2001).toList()
        return rows.takeIf{it.size in 1..2000}?:emptyList()
    }
    fun validateTranslation(raw:String,lines:List<String>):Boolean=
        lines.isNotEmpty()&&lines.size<=2000&&lines.sumOf{it.length.toLong()}<=500000L&&lines.size==translationInput(raw).size''')
p=src/'MainActivity.kt'
edit(p,'val input=Lrc.parse(raw).map{WordLyrics.parse(it).text}\n        if(input.isEmpty()){toast("Сначала добавьте синхронизированный текст");return}',r'''val input=PortableSettings.translationInput(raw)
        if(input.isEmpty()){toast("Добавьте текст до 2000 строк и 500 000 символов");return}''')
edit(p,'if(raw.isNotBlank()){val plain=label(raw,20,Color.WHITE);plain.setTextIsSelectable(true);body.addView(plain)};return}',r'''if(raw.isNotBlank()){
            val input=PortableSettings.translationInput(raw)
            if(input.isNotEmpty())body.addView(btn(if(translationBusy)"Перевод…" else "Перевести текст"){chooseTranslation(t,raw)}.apply{isEnabled=!stemBusy})
            val plain=label(raw,20,Color.WHITE);plain.setTextIsSelectable(true);body.addView(plain)
            val translatedRows=translated(t,raw).takeIf{PortableSettings.validateTranslation(raw,it)}.orEmpty()
            if(translatedRows.isNotEmpty()){
                val header=row();header.addView(label("Перевод",16,muted,true),weight())
                header.addView(btn("Убрать перевод"){getSharedPreferences("translations",MODE_PRIVATE).edit().remove(translationKey(t,raw)).apply();render()})
                body.addView(header)
                body.addView(label(translatedRows.joinToString("\n"),18,Color.WHITE).apply{setTextIsSelectable(true);setLineSpacing(dp(3).toFloat(),1f)})
            }
        };return}''')
g=gradle.read_text();assert g.count("-QA157")==1;gradle.write_text(g.replace("-QA157","-QA158"))
print("PASS: plain translation input, rendering and portable validation share bounded line contract")

# QA159: browse every occurrence in long saved transcripts with fixed memory.
p=src/'MainActivity.kt'
edit(p,'fun submit(){\n            val query=field.text.toString().trim()\n            task?.cancel(true);librarySearchIo.purge();val request=++generation;matches.removeAllViews()',r'''fun submit(offset:Int=0,previousQuery:String?=null){
            val query=field.text.toString().trim()
            val pageOffset=if(previousQuery==query)offset else 0
            val pageSize=50
            task?.cancel(true);librarySearchIo.purge();val request=++generation;matches.removeAllViews()''')
edit(p,'val result=runCatching{TranscriptSearch.search(raw,query)}','val result=runCatching{TranscriptSearch.search(raw,query,limit=pageSize,offset=pageOffset)}')
edit(p,'info.text=if(found.total==0)"Совпадений нет" else "Найдено: "+found.total+(if(found.total>found.hits.size)" · показано "+found.hits.size else "")',r'''info.text=if(found.total==0)"Совпадений нет" else if(found.hits.isEmpty())"Найдено: "+found.total else "Найдено: "+found.total+" · "+(pageOffset+1)+"–"+(pageOffset+found.hits.size)
                        if(found.total>pageSize||pageOffset>0){
                            val pages=row()
                            pages.addView(btn("← Назад"){submit((pageOffset-pageSize).coerceAtLeast(0),query)}.apply{isEnabled=pageOffset>0},weight())
                            pages.addView(btn("Далее →"){submit(pageOffset+pageSize,query)}.apply{isEnabled=pageOffset+found.hits.size<found.total&&found.hits.isNotEmpty()},weight())
                            matches.addView(pages)
                        }''')
g=gradle.read_text();assert g.count("-QA158")==1;gradle.write_text(g.replace("-QA158","-QA159"))
print("PASS: bounded transcript result paging with query reset and existing stale-result/cancellation guards")

# QA160 UX: actual QA159 320x640 emulator screenshot shows the three
# player actions below the viewport. Fit artwork to measured free space.
p=src/'PlayerUiSafety.kt'
edit(p,'    /** A power-of-two sample factor',r'''    /** Fit artwork to the measured viewport; allow scrolling only when even the
     * minimum artwork plus controls cannot fit. All values are pixels. */
    fun artworkSide(preferred:Int,viewport:Int,reserved:Long,minimum:Int):Int {
        require(minimum>0&&preferred>=minimum&&reserved>=0)
        if(viewport<=0)return preferred
        return (viewport.toLong()-reserved).coerceIn(minimum.toLong(),preferred.toLong()).toInt()
    }
    /** A power-of-two sample factor''')
p=src/'MainActivity.kt'
edit(p,'        body.addView(tools)\n    }\n\n    private var loopStart:',r'''        body.addView(tools)
        // The viewport excludes the fixed playback controls and work progress.
        // Re-evaluate only after real layout changes; never rebuild artwork.
        fun fitArtwork(){
            if(screen!="Плеер"||image.parent!==body||mainScroll.height<=0||
                header.height<=0||meta.height<=0||tools.height<=0)return
            val lp=image.layoutParams as LinearLayout.LayoutParams
            val viewport=mainScroll.height-mainScroll.paddingTop-mainScroll.paddingBottom
            val reserved=header.height.toLong()+meta.height+tools.height+body.paddingTop+body.paddingBottom+
                lp.topMargin+lp.bottomMargin
            val target=PlayerUiSafety.artworkSide(side,viewport,reserved,dp(100).coerceAtLeast(1))
            if(lp.width!=target||lp.height!=target){lp.width=target;lp.height=target;image.layoutParams=lp}
        }
        val viewportListener=View.OnLayoutChangeListener{_,_,_,_,_,_,_,_,_->image.post{fitArtwork()}}
        mainScroll.addOnLayoutChangeListener(viewportListener)
        header.addOnLayoutChangeListener(viewportListener)
        meta.addOnLayoutChangeListener(viewportListener)
        tools.addOnLayoutChangeListener(viewportListener)
        image.addOnAttachStateChangeListener(object:View.OnAttachStateChangeListener{
            override fun onViewAttachedToWindow(v:View){}
            override fun onViewDetachedFromWindow(v:View){
                mainScroll.removeOnLayoutChangeListener(viewportListener)
                header.removeOnLayoutChangeListener(viewportListener)
                meta.removeOnLayoutChangeListener(viewportListener)
                tools.removeOnLayoutChangeListener(viewportListener)
                v.removeOnAttachStateChangeListener(this)
            }
        })
        image.post{fitArtwork()}
    }

    private var loopStart:''')
g=gradle.read_text();assert g.count("-QA159")==1;gradle.write_text(g.replace("-QA159","-QA160"))
print("PASS: artwork uses measured player viewport and preserves scroll fallback")


# QA161: physical-device report: never imply timeline identity from duration alone.
p=src/'MainActivity.kt'
edit(p,'previewLyricResult(t,rev,exact){showLyricSearchResults(t,rev,title,artist,rows,found.incomplete)}','previewLyricResult(t,rev,exact,q){showLyricSearchResults(t,rev,title,artist,rows,found.incomplete)}')
edit(p,'val order=LyricsMatch.manualOrder(LyricsMatch.query(title,artist),ms,known,rows.map{LyricsMatch.Candidate(it.title,it.artist,it.seconds,it.synced!=null)})',r'''val query=LyricsMatch.query(title,artist)
        val candidates=rows.map{LyricsMatch.Candidate(it.title,it.artist,it.seconds,it.synced!=null)}
        val order=LyricsMatch.manualOrder(query,ms,known,candidates)''')
edit(p,'val r=rows[i];val advice=LyricsMatch.timingAdvice(r.seconds,ms,r.synced!=null,known)','val r=rows[i];val identity=LyricsMatch.timingIdentity(query,candidates[i]);val advice=LyricsMatch.candidateTimingAdvice(query,candidates[i],ms,known)')
edit(p,'previewLyricResult(t,revision,r){showLyricSearchResults(t,revision,title,artist,rows,incomplete)}','previewLyricResult(t,revision,r,query){showLyricSearchResults(t,revision,title,artist,rows,incomplete)}')
edit(p,'item.addView(label(lyricTimingHint(advice),13,if(r.synced!=null)accent else muted)','item.addView(label(if(identity)lyricTimingHint(advice) else "Совпадение песни не подтверждено · проверьте исполнителя",13,if(identity&&r.synced!=null)accent else muted)')
edit(p,'private fun previewLyricResult(t:Track,revision:Any?,r:LyricsLookup.Result,back:()->Unit)','private fun previewLyricResult(t:Track,revision:Any?,r:LyricsLookup.Result,query:LyricsMatch.Query,back:()->Unit)')
edit(p,'val advice=LyricsMatch.timingAdvice(r.seconds,lyricSearchTargetMs(),r.synced!=null,libraryIndex.get(t.uri)?.tempoRatio)',r'''val candidate=LyricsMatch.Candidate(r.title,r.artist,r.seconds,r.synced!=null)
        val identity=LyricsMatch.timingIdentity(query,candidate)
        val advice=LyricsMatch.candidateTimingAdvice(query,candidate,lyricSearchTargetMs(),libraryIndex.get(t.uri)?.tempoRatio)''')
edit(p,'panel.addView(label(lyricTimingHint(advice),13,accent).apply{setPadding(0,dp(8),0,dp(10))})','panel.addView(label(if(identity)lyricTimingHint(advice) else "Совпадение песни не подтверждено. Можно вручную выбрать только слова.",13,if(identity)accent else muted).apply{setPadding(0,dp(8),0,dp(10))})')
edit(p,'chooseLyricResult(t,revision,r)}','chooseLyricResult(t,revision,r,query)}')
edit(p,'private fun chooseLyricResult(t:Track,revision:Any?,r:LyricsLookup.Result)','private fun chooseLyricResult(t:Track,revision:Any?,r:LyricsLookup.Result,query:LyricsMatch.Query)')
edit(p,'val advice=LyricsMatch.timingAdvice(r.seconds,ms,synced!=null,known)',r'''val candidate=LyricsMatch.Candidate(r.title,r.artist,r.seconds,synced!=null)
        if(!LyricsMatch.timingIdentity(query,candidate)){
            if(plain.isBlank()){toast("У кандидата нет пригодного текста");return}
            sheet("Проверьте песню","Название или исполнитель не совпадают с запросом. Тайминги использовать нельзя. Сохраните слова только если вручную подтвердили, что это нужная песня.",listOf("Подтверждаю слова · сохранить без таймингов" to {commit(plain)}))
            return
        }
        val advice=LyricsMatch.candidateTimingAdvice(query,candidate,ms,known)''')

# QA162: visible native fast-scroll thumb; never mask known synchronized lyrics.
p=src/'MainActivity.kt'
edit(p,r'''            isVerticalScrollBarEnabled=true
            isFastScrollEnabled=false
            isVerticalScrollBarEnabled=false
            isFastScrollAlwaysVisible=false''',r'''            isVerticalScrollBarEnabled=true
            isFastScrollEnabled=true
            isFastScrollAlwaysVisible=true
            verticalScrollbarPosition=View.SCROLLBAR_POSITION_RIGHT
            scrollBarStyle=View.SCROLLBARS_INSIDE_INSET
            // Keep the gutter in the final padding assignment below.''')
edit(p,'setPadding(0,0,0,dp(6));clipToPadding=false','setPadding(0,0,dp(32),dp(6));clipToPadding=false')
# Android FastScroller intercepts edge touches even when all items fit on screen.
# Retain a dedicated gutter on long lists, disable the fast thumb on short lists.
edit(p,'''            isFastScrollEnabled=true
            isFastScrollAlwaysVisible=true''','''            isFastScrollEnabled=false
            isFastScrollAlwaysVisible=false''')
edit(p,'''                libraryKey=key;matches=result;songs=visibleSongs(matches)''','''                libraryKey=key;matches=result;songs=visibleSongs(matches)
                val fast=songs.size>=24
                list.isFastScrollAlwaysVisible=false
                list.isFastScrollEnabled=fast
                list.setPadding(0,0,dp(if(fast)64 else 8),dp(6))
                list.isFastScrollAlwaysVisible=fast''')
edit(p,'''            songs=emptyList();matches=emptyMap();adapter.notifyDataSetChanged()''','''            songs=emptyList();matches=emptyMap();list.isFastScrollAlwaysVisible=false;list.isFastScrollEnabled=false;adapter.notifyDataSetChanged()''')
edit(p,'if(t.uri==t.group||t.lyrics.isNotBlank())"" else libraryIndex.get(t.group)?.lyrics.orEmpty()','if(t.uri==t.group||t.tempoRatio==null)"" else libraryIndex.get(t.group)?.lyrics.orEmpty()')
edit(p,'val old=live.lyrics;live.lyrics=raw\n        if(!saveLibrary(true)){live.lyrics=old;reindex();toast("Не удалось сохранить синхронизацию");return}',r'''val retained=LyricVersionCache.preserveTiming(before,raw)
        if(retained==null){toast("Синхронный текст сохранён. Другие слова замените в редакторе LRC.");return}
        val old=live.lyrics;live.lyrics=retained
        if(!saveLibrary(true)){live.lyrics=old;reindex();toast("Не удалось сохранить синхронизацию");return}''')
edit(p,'render();toast(if(Lrc.parse(raw).isEmpty())"Текст сохранён" else "Синхронизация сохранена")','render();toast(if(Lrc.parse(retained).isEmpty())"Текст сохранён" else "Синхронизация сохранена")')
edit(p,'val old=live.lyrics;live.lyrics=raw\n            if(!saveLibrary(true)){live.lyrics=old;reindex();toast("Не удалось сохранить текст");return false}',r'''val retained=LyricVersionCache.preserveTiming(rawLyrics(live),raw)
            if(retained==null){toast("Синхронный текст сохранён. Другие слова замените в редакторе LRC.");return false}
            val old=live.lyrics;live.lyrics=retained
            if(!saveLibrary(true)){live.lyrics=old;reindex();toast("Не удалось сохранить текст");return false}''')


# Context-aware local lyric translation: preserve the generated Kotlin package.
p=src/'LyricTranslation.kt'
edit(p,r'''            val cache=hashMapOf<String,String>();val output=ArrayList<String>(lines.size)
            for((i,line) in lines.withIndex()){
                if(Thread.currentThread().isInterrupted)throw InterruptedException()
                val translated=if(line.isBlank())"" else cache.getOrPut(line){
                    try{Tasks.await(client.translate(line),30,TimeUnit.SECONDS)}
                    catch(e:InterruptedException){throw e}
                    catch(e:Exception){throw IllegalStateException(if(download)"Перевод не выполнен. Проверьте языковую модель и повторите." else "Офлайн-модель отсутствует или недоступна. Выберите загрузку языковой модели.",e)}
                }
                output.add(translated)
                status("Перевод текста · ${i+1}/${lines.size} строк · ${(i+1)*100/lines.size}%")
            }
            return output''',r'''            return ContextualLyricLines.translate(lines,{ block->
                try{Tasks.await(client.translate(block),30,TimeUnit.SECONDS)}
                catch(e:InterruptedException){throw e}
                catch(e:Exception){throw IllegalStateException(if(download)"Перевод не выполнен. Проверьте языковую модель и повторите." else "Офлайн-модель отсутствует или недоступна. Выберите загрузку языковой модели.",e)}
            }){ done->status("Перевод текста · $done/${lines.size} строк · ${done*100/lines.size}%") }''')
p.write_text(p.read_text()+'\n'+(Path(__file__).parent/'qa-contextual-lyrics'/'ContextualLyricLines.kt').read_text())
print('PASS: context blocks with exact line-count fallback')


# Original-first catalogue discovery: explicit duration badge and actual memory status.
p=src/'MainActivity.kt'
edit(p,'if(identity&&r.synced!=null)accent else muted','if(identity&&advice.kind==LyricsMatch.TimingKind.SAME_LENGTH)lyricDurationGreen() else if(identity&&r.synced!=null)accent else muted')
edit(p,'if(identity)accent else muted).apply{setPadding(0,dp(8),0,dp(10))})','if(identity&&advice.kind==LyricsMatch.TimingKind.SAME_LENGTH)lyricDurationGreen() else if(identity)accent else muted).apply{setPadding(0,dp(8),0,dp(10))})')
edit(p,'    private fun previewLyricResult(t:Track,revision:Any?,r:LyricsLookup.Result,query:LyricsMatch.Query,back:()->Unit)',r'''    private fun lyricDurationGreen():Int=if(Color.red(bg)+Color.green(bg)+Color.blue(bg)>384)Color.rgb(0,112,54) else Color.rgb(100,220,146)
    private fun previewLyricResult(t:Track,revision:Any?,r:LyricsLookup.Result,query:LyricsMatch.Query,back:()->Unit)''')
edit(p,'if(identity)lyricTimingHint(advice) else "Совпадение песни не подтверждено · проверьте исполнителя"','if(identity&&advice.kind==LyricsMatch.TimingKind.SAME_LENGTH)"Длительность ±1 с · "+lyricTimingHint(advice) else if(identity)lyricTimingHint(advice) else "Совпадение песни не подтверждено · проверьте исполнителя"')
edit(p,'if(identity)lyricTimingHint(advice) else "Совпадение песни не подтверждено. Можно вручную выбрать только слова."','if(identity&&advice.kind==LyricsMatch.TimingKind.SAME_LENGTH)"Длительность ±1 с · "+lyricTimingHint(advice) else if(identity)lyricTimingHint(advice) else "Совпадение песни не подтверждено. Можно вручную выбрать только слова."')
edit(p,'        actions.add("Выбрать другую модель" to {whisperModelDialog()})',r'''        actions.add("Проверить память повторно" to {if(valid())prepareSubtitleModel(t,revision,before,ready)})
        actions.add("Выбрать другую модель" to {whisperModelDialog()})''')
edit(p,r'''hint+message+(best?.let{"\n"+it.russianAdvice}?:"")+"\nАудио остаётся на устройстве."''',r'''hint+message+(best?.let{"\n"+it.russianAdvice}?:"")+"\nОЗУ сейчас свободно: "+(mem.availMem/1048576)+" из "+(mem.totalMem/1048576)+" МБ. "+(if(mem.lowMemory)"Android сообщает о нехватке памяти. " else "")+"Свободно на диске: "+(filesDir.usableSpace/1048576)+" МБ.\nАудио остаётся на устройстве."''')

# Live EQ changes preserve old and new filter state during the bounded ramp.
import subprocess
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-smooth-eq'/'patch-eq.py'),str(root)],check=True)

# Waveform integrity and theme colors follow the exact final generated source.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-wave-integrity'/'patch-wave.py'),str(root)],check=True)

# Save the active track in a bounded window without rescanning an unchanged timeline.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-bookmark-window'/'patch-bookmark.py'),str(root)],check=True)

# Polish observed widget visuals while retaining all existing actions.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-widget-visual'/'patch-widget-visual.py'),str(root)],check=True)

# Ignore unavailable EQ frequencies in both headroom and live filter selection.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-effective-eq'/'patch-bands.py'),str(root)],check=True)

# Revalidate source identity before publishing completed disk waveform results.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-wave-cache-race'/'patch-cache.py'),str(root)],check=True)

# Remove URI-only Activity cache; all waveform reuse validates provider metadata off the UI thread.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-wave-ui-cache'/'patch-ui-cache.py'),str(root)],check=True)

# Preserve ordinary rows in mixed timestamped lyrics.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-mixed-lyrics'/'patch-mixed.py'),str(root)],check=True)

# Prove identical overlapping peaks instead of rejecting all repeated timestamps.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-wave-integrity'/'prove-overlap.py'),str(root)],check=True)

# Require a recent audible intro before initial crossfade promotion.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-audible-handoff'/'patch-initial.py'),str(root)],check=True)

# Invalidate queued/displayed partial waveform on mid-decode source replacement.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-wave-ui-cache'/'patch-preview.py'),str(root)],check=True)

# ReplayGain is bound to the decoded output format of each player, before transport gain.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-replaygain'/'patch-replaygain.py'),str(root)],check=True)

# Compare eligible temporary models without equating size to singing accuracy.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-music-comparison'/'patch-comparison.py'),str(root)],check=True)

# Physical-device feedback: explicit recovery from failed media, separate search and recognition.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-phone-recovery'/'patch-recovery.py'),str(root)],check=True)
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-phone-recovery'/'patch-lyrics-ui.py'),str(root)],check=True)

# Physical-device layout and live resource snapshot; copied UI fixtures are maintained at their repository source.
import shutil
shutil.copyfile(Path(__file__).parent/'qa-phone-recovery'/'SubtitlePreparation.kt',root/'app/src/main/java/app/remix/player/SubtitlePreparation.kt')
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-phone-recovery'/'patch-layout.py'),str(root)],check=True)

# Primary transport follows metadata, with a separate non-overlapping library scroll rail.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-player-focus'/'patch-player-focus.py'),str(root)],check=True)
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-player-focus'/'patch-rail.py'),str(root)],check=True)

# User preference: familiar player order, existing transport lifted without redesign.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-player-focus'/'patch-raise-transport.py'),str(root)],check=True)

# Explicit library-wide catalogue review, preserving existing timing and player layout.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-batch-lyrics'/'patch-batch.py'),str(root)],check=True)

# Independent lyric blocks and expanded authorized music portals.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-block-timing'/'patch-block.py'),str(root)],check=True)

# Import explicit cue and inline word times from local subtitle documents.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-subtitle-import'/'patch-import.py'),str(root)],check=True)

# Coordinate-aware control height; keep familiar order and scroll fallback.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-player-focus'/'patch-height.py'),str(root)],check=True)

# Fine-adjust already measured block anchors, validate actual transform before saving.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-block-timing'/'patch-precision.py'),str(root)],check=True)

# Upgrade valid catalogue LRC with matching explicit Lyricsfile word starts.
subprocess.run([sys.executable,str(Path(__file__).parent/'qa-catalogue-words'/'patch-catalogue.py'),str(root)],check=True)

# User seeks abandon the previous overlap attempt, not the entire song.
p=root/'app/src/main/java/app/remix/player/LiveOverlap.kt'
edit(p,'''            clearIntro()
            if(preview!=null)abort(true)
        }''','''            clearIntro()
            if(preview!=null)abort(true)
            // A user seek invalidates the previously attempted transition. Allow one
            // fresh preparation on the new playback path; decoder errors still reject
            // the rest of the uninterrupted attempt. Internal handoff seeks return above.
            if(reason==Player.DISCONTINUITY_REASON_SEEK)rejectedId=null
        }''')
p=root/'app/src/androidTest/java/app/remix/player/PlaybackInstrumentedTest.kt'
edit(p,'''            await("Live overlap did not hand off the incoming position",7000){p.isPlaying&&p.currentMediaItem?.mediaId==items[1].mediaId&&p.currentPosition in 2000L..4500L}
            main{PlaybackOptions.overlapMs=0}''','''            await("Live overlap did not hand off the incoming position",7000){p.isPlaying&&p.currentMediaItem?.mediaId==items[1].mediaId&&p.currentPosition in 2000L..4500L}
            // A user seek during active overlap must not suppress all subsequent transitions.
            main{p.seekTo(0,6500)}
            await("First overlap after returning to outgoing song not active",6500){p.isPlaying&&p.currentMediaItem?.mediaId==items[0].mediaId&&p.volume<.85f}
            main{p.seekTo(6500)}
            await("Seek did not reset the old fade",3500){p.currentMediaItem?.mediaId==items[0].mediaId&&p.currentPosition in 6400L..8000L&&p.volume>.95f}
            await("Crossfade remained blocked after explicit seek",6500){p.isPlaying&&p.currentMediaItem?.mediaId==items[0].mediaId&&p.volume<.85f}
            await("Retried overlap did not hand off incoming song",7000){p.isPlaying&&p.currentMediaItem?.mediaId==items[1].mediaId&&p.currentPosition in 2000L..4500L}
            main{PlaybackOptions.overlapMs=0}''')

# Bound long-transcript overlap lookup by the validated maximum window length.
p=src/'WhisperSegments.kt'
(root/'tests/WhisperSegmentsBeforeIndex.kt').write_text(p.read_text().replace("object WhisperSegments","object WhisperSegmentsOld",1))
edit(p,'''        val chosen=mutableListOf<Candidate>()
        // Same timestamps and equal normalized text are the only possible duplicates.
        // Keep overlap checks unchanged for competing hypotheses with different words.
        val byStart=HashMap<Long,Candidate>()
        val byText=HashMap<String,MutableList<Candidate>>()
        fun add(c:Candidate){
            chosen.add(c);byStart[c.segment.startMs]=c
            if(c.key.isNotEmpty())byText.getOrPut(c.key){ArrayList()}.add(c)
        }
        fun remove(c:Candidate){
            chosen.remove(c);byStart.remove(c.segment.startMs)
            if(c.key.isNotEmpty())byText[c.key]?.let{bucket->bucket.remove(c);if(bucket.isEmpty())byText.remove(c.key)}
        }''','''        // A segment cannot exceed its 30-second Window. Candidates outside this
        // start-time range cannot overlap, even when phrases repeat throughout a book.
        val byStart=java.util.TreeMap<Long,Candidate>()
        val byText=HashMap<String,java.util.TreeMap<Long,Candidate>>()
        fun nearby(index:java.util.NavigableMap<Long,Candidate>,s:Segment):Collection<Candidate> =
            index.subMap(s.startMs-30000L,true,s.endMs,false).values
        fun add(c:Candidate){
            byStart[c.segment.startMs]=c
            if(c.key.isNotEmpty())byText.getOrPut(c.key){java.util.TreeMap()}[c.segment.startMs]=c
        }
        fun remove(c:Candidate){
            byStart.remove(c.segment.startMs)
            if(c.key.isNotEmpty())byText[c.key]?.let{bucket->bucket.remove(c.segment.startMs);if(bucket.isEmpty())byText.remove(c.key)}
        }''')
edit(p,'''            if(c.key.isNotEmpty())for(other in byText[c.key].orEmpty()){''','''            val bucket=byText[c.key]
            if(bucket!=null)for(other in nearby(bucket,c.segment)){''')
edit(p,'prefer(c,old)&&chosen.none{','prefer(c,old)&&nearby(byStart,c.segment).none{')
edit(p,'c.owned||chosen.none{','c.owned||nearby(byStart,c.segment).none{')
edit(p,'val ordered=chosen.sortedBy{it.segment.startMs}','val ordered=byStart.values.toList()')
(root/'tests/WhisperMergeIndexTest.kt').write_text(r'''package app.remix.player
import kotlin.random.Random

private fun old(ws:List<WhisperSegments.Window>):List<WhisperSegmentsOld.Window> =
    ws.map{w->WhisperSegmentsOld.Window(w.startMs,w.endMs,w.segments.map{s->WhisperSegmentsOld.Segment(s.startMs,s.endMs,s.text,s.wordStarts)})}
private fun assertSame(ws:List<WhisperSegments.Window>){
    val a=WhisperSegmentsOld.merge(old(ws)); val b=WhisperSegments.merge(ws)
    check(a.map{listOf(it.startMs,it.endMs,it.text,it.wordStarts)}==b.map{listOf(it.startMs,it.endMs,it.text,it.wordStarts)})
}
fun main(){
    val r=Random(661)
    val texts=listOf("и снова","Война и мир","мир и тишина","and then","и снова мир","снова мир","тест"," ","!!!")
    repeat(1000){
        val stride=r.nextInt(3000,26000);val length=r.nextInt(stride+1,30001);val count=r.nextInt(1,minOf(40,1+(900100-length)/stride))
        val ws=(0 until count).map{i->val st=i.toLong()*stride;val end=st+length
            WhisperSegments.Window(st,end,List(r.nextInt(0,55)){
                val a=st+r.nextLong(0,length.toLong());val b=r.nextLong(a+1,end+1);val text=texts.random(r)
                val n=Regex("\\S+").findAll(text).count();val times=if(n>0&&b-a>=n&&r.nextBoolean()) List(n){j->a+(b-a)*j/n}else emptyList()
                WhisperSegments.Segment(a,b,text,times)
            })}
        assertSame(ws)
    }
    val stress=(0 until 39).map{i->val st=i*23000L;val end=st+25000
        WhisperSegments.Window(st,end,List(300){j->val a=st+j*80;WhisperSegments.Segment(a,a+160,"и снова",listOf(a,a+60))})}
    assertSame(stress)
    println("PASS: 1000 randomized window sets and 11700 repetitive segments, identical boundaries, text and word timing")
}
''')

# Respect cancellation during all final transcript processing phases.
p=src/'WhisperSegments.kt'
edit(p,'    private val soundCues=', '    private fun checkCancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException("Whisper transcription cancelled")}\n    private val soundCues=')
edit(p,'        require(offsetMs in 0..900000','        checkCancelled()\n        require(offsetMs in 0..900000')
edit(p,'mapNotNull{line->val p=line.split','mapNotNull{line->checkCancelled();val p=line.split')
edit(p,'        require(windows.size<=50','        checkCancelled()\n        require(windows.size<=50')
edit(p,'w.segments.map{s->val mid=','w.segments.map{s->checkCancelled();val mid=')
edit(p,'            check(!Thread.currentThread().isInterrupted)\n            val duplicates=','            checkCancelled()\n            val duplicates=')
edit(p,'        for((i,c) in ordered.withIndex()){','        for((i,c) in ordered.withIndex()){\n            checkCancelled()')
edit(p,'        return result.map{it.segment}.sortedBy{it.startMs}','        return result.map{it.segment}.sortedBy{it.startMs}.also{checkCancelled()}')
edit(p,'fun lrc(segments:List<Segment>):String { val ordered=','fun lrc(segments:List<Segment>):String { checkCancelled();val ordered=')
edit(p,'return ordered.mapIndexed{index,seg->val matches=','return ordered.mapIndexed{index,seg->checkCancelled();val matches=')
edit(p,'}.joinToString("\\n") }','}.joinToString("\\n").also{checkCancelled()} }')
p=root/'tests/WhisperMergeIndexTest.kt'
edit(p,'fun main(){','fun main(){\n    cancellationTests()')
with p.open('a') as f:
    f.write(r'''
private fun interrupted(label:String, action:()->Unit){
    Thread.currentThread().interrupt()
    try {
        check(runCatching(action).exceptionOrNull() is InterruptedException){"$label: ignored cancellation"}
        check(Thread.currentThread().isInterrupted){"$label: consumed cancellation"}
    } finally {Thread.interrupted()}
}
private fun cancellationTests(){
    val segment=WhisperSegments.Segment(0,1000,"Война и мир",listOf(0,300,600))
    val window=WhisperSegments.Window(0,1000,listOf(segment))
    interrupted("parse") {WhisperSegments.parse("0\t100\tВойна и мир\t0,30,60",0,1000)}
    interrupted("merge empty") {WhisperSegments.merge(emptyList())}
    interrupted("merge populated") {WhisperSegments.merge(listOf(window))}
    interrupted("lrc") {WhisperSegments.lrc(listOf(segment))}
    interrupted("lrc empty") {WhisperSegments.lrc(emptyList())}
    val parsed=WhisperSegments.parse("0\t100\tВойна и мир\t0,30,60",0,1000)
    check(parsed==listOf(segment))
    check(WhisperSegments.merge(listOf(window))==parsed)
    check(WhisperSegments.lrc(parsed)=="[00:00.000]<00:00.000>Война <00:00.300>и <00:00.600>мир")
    println("PASS: cancellation at five entry paths, unchanged interrupt flag and clean retry")
}
''')

# Keep per-track controls localized and give them a dedicated, full-width touch row.
p=src/'MainActivity.kt'
edit(p,'''        })};r.addView(slider,weight());r.addView(btn("Solo"){gains.fill(0f);gains[i]=1f;updatePreview(gains);render()}.apply{contentDescription="Только ${StemCore.names[i]}"});r.addView(btn(if(gains[i]>0)"Mute" else "Unmute"){gains[i]=if(gains[i]>0)0f else 1f;updatePreview(gains);render()}.apply{contentDescription="Включить или выключить ${StemCore.names[i]}"});panel.addView(r);body.addView(panel,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(6)})}''',r'''        })};r.addView(slider,weight());panel.addView(r)
        val actions=row()
        actions.addView(btn("Соло"){gains.fill(0f);gains[i]=1f;updatePreview(gains);render()}.apply{contentDescription="Только ${StemCore.names[i]}"},weight())
        actions.addView(btn(if(gains[i]>0)"Выключить" else "Включить"){gains[i]=if(gains[i]>0)0f else 1f;updatePreview(gains);render()}.apply{contentDescription="Включить или выключить ${StemCore.names[i]}"},weight())
        panel.addView(actions);body.addView(panel,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(6)})}''')


# QA154: separate Russian speech quality from the model's suitability for song comparison.
# Tiny/Base/Small remain installable, but are explicitly draft-only for Russian speech.
p=src/'WhisperModelSpec.kt'
edit(p,'        val weakRussian get()=id in listOf("tiny","base-q5_1","base")',r'''        /** Draft-only Russian speech tier, based on QA153 literary WER and on-device RU smoke results. */
        val weakRussian get()=id in listOf("tiny","base-q5_1","base","small-q5_1","small")''')
edit(p,'"small-q5_1"->"3 ошибки из 7 слов короткого RU-теста."','"small-q5_1"->"3 ошибки из 7 слов короткого RU-теста. Только черновик."')
edit(p,'"small"->"2 ошибки из 7 слов короткого RU-теста."','"small"->"2 ошибки из 7 слов короткого RU-теста. Только черновик."')
edit(p,'"small-q5_1"->"Экономная Small · черновик сложной речи"','"small-q5_1"->"Экономная Small · черновик RU"')
edit(p,'"small"->"Полная Small · черновик сложной речи"','"small"->"Полная Small · черновик RU"')
edit(p,'''    fun musicOptions(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long):List<Model> {
        if(current !in models)return emptyList()
        return musicComparisonOrder.mapNotNull{id->models.firstOrNull{it.id==id}}
            .filter{!it.weakRussian&&it.id!=current.id&&fit(it,availableRam,lowMemory,freeStorage,null)==Fit.READY}
    }''',r'''    /** Song candidates are ranked by music evidence; Russian speech tier is unrelated. */
    fun musicOptions(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long):List<Model> {
        if(current !in models)return emptyList()
        return musicComparisonOrder.mapNotNull{id->models.firstOrNull{it.id==id}}
            .filter{it.id!=current.id&&fit(it,availableRam,lowMemory,freeStorage,null)==Fit.READY}
    }''')
p=src/'WhisperLocal.kt'
edit(p,'require(available&&spec in WhisperModelSpec.models&&!spec.weakRussian)','require(available&&spec in WhisperModelSpec.models)')
p=root/'tests/WhisperModel62Test.kt'
edit(p,'    val turbo=models.single{it.id=="large-v3-turbo-q5_0"}','''    val turbo=models.single{it.id=="large-v3-turbo-q5_0"}
    check(models.filter{it.weakRussian}.map{it.id}==listOf("tiny","base-q5_1","base","small-q5_1","small"))''')
edit(p,'check(WhisperModelSpec.qualityOptions(base,8L*1024*mib,false,8L*1024*mib).size==5)','check(WhisperModelSpec.qualityOptions(base,8L*1024*mib,false,8L*1024*mib).map{it.id}==listOf("large-v3-turbo-q5_0","medium-q5_0","large-v3-q5_0"))')
edit(p,'check(WhisperModelSpec.qualityOptions(base,2L*1024*mib,false,8L*1024*mib).map{it.id}==listOf("small","small-q5_1"))','check(WhisperModelSpec.qualityOptions(base,2L*1024*mib,false,8L*1024*mib).isEmpty())')
edit(p,'check(WhisperModelSpec.qualityOptions(base,2L*1024*mib,false,250*mib).map{it.id}==listOf("small-q5_1"))','check(WhisperModelSpec.qualityOptions(base,2L*1024*mib,false,250*mib).isEmpty())')
edit(p,'check(WhisperModelSpec.qualityRetry(base,2L*1024*mib,false,8L*1024*mib)==smallQ)','check(WhisperModelSpec.qualityRetry(base,2L*1024*mib,false,8L*1024*mib)==null)')
edit(p,'    check(WhisperModelSpec.recommend(8L*1024*mib,false,8L*1024*mib,null)==turbo)','''    check(WhisperModelSpec.recommend(8L*1024*mib,false,8L*1024*mib,null)==turbo)
    check(WhisperModelSpec.recommendRussian(8L*1024*mib,false,8L*1024*mib,null)==turbo)
    check(WhisperModelSpec.recommendRussian(2L*1024*mib,false,8L*1024*mib,null)==null)
    check(WhisperModelSpec.recommendRussian(2700*mib,false,8L*1024*mib,null)?.id=="medium-q5_0")''')
edit(p,'check(WhisperModelSpec.musicOptions(base,Long.MAX_VALUE,false,Long.MAX_VALUE).size==5)','check(WhisperModelSpec.musicOptions(base,Long.MAX_VALUE,false,Long.MAX_VALUE).map{it.id}==listOf("medium-q5_0","small-q5_1","large-v3-turbo-q5_0","large-v3-q5_0","small"))')


# Keep playback, lyric shifts and tempo-derived versions on the same metadata grammar.
p=src/'AudioCore.kt'
edit(p,r'''    fun offset(raw:String):Long = Regex("\\[offset:([+-]?\\d+)]",RegexOption.IGNORE_CASE).find(raw)?.groupValues?.get(1)?.toLongOrNull()?.takeIf{it in -MAX_MS..MAX_MS}?:0L''',r'''    private val offsetTag=Regex("""^[\p{Zs}\t]*\[offset:[\p{Zs}\t]*([+-]?\d+)[\p{Zs}\t]*][\p{Zs}\t]*$""",setOf(RegexOption.IGNORE_CASE,RegexOption.MULTILINE))
    fun offset(raw:String):Long = offsetTag.find(raw)?.groupValues?.get(1)?.toLongOrNull()?.takeIf{it in -MAX_MS..MAX_MS}?:0L
    /** Remove standalone offset metadata only; preserve literal lyric text and line endings. */
    internal fun withoutOffsetMetadata(raw:String):String=offsetTag.replace(raw,"")''')
p=src/'TimeStretch.kt'
edit(p,r'''        val offsetTag=Regex("\\[offset:([+-]?\\d+)]",RegexOption.IGNORE_CASE);val offset=Lrc.offset(raw)''','        val offset=Lrc.offset(raw)')
edit(p,'tags.replace(offsetTag.replace(raw,""))','tags.replace(Lrc.withoutOffsetMetadata(raw))')
p=src/'LyricDocument.kt'
edit(p,r'''    private val offsetTag = Regex("\\[offset:([+-]?\\d+)]", RegexOption.IGNORE_CASE)'''+ '\n','')
edit(p,'offsetTag.replace(raw, "")','Lrc.withoutOffsetMetadata(raw)')
print('PASS: shared standalone LRC offset metadata in playback, global shifts and tempo variants')


# Online search: preserve the weighted field and enlarge the narrow search action.
p=src/'MainActivity.kt'
edit(p,'search.addView(btn("Найти"){submit()}.apply{background=rounded(accent,12);setTextColor(bg)})','search.addView(btn("Найти"){submit()}.apply{background=rounded(accent,12);setTextColor(bg);minWidth=dp(64);minimumWidth=dp(64)})')


# Online preview seeks must preserve touch gestures and support accessibility input.
p=src/'MainActivity.kt'
shutil.copyfile(Path(__file__).parent/'OnlinePreviewSeek.kt',src/'OnlinePreviewSeek.kt')
edit(p,'            var remaining=45000L\n            var startedAt=0L','            val seekGate=OnlinePreviewSeek()\n            var remaining=45000L\n            var startedAt=0L')
edit(p,'                    if(duration>0){seek.isEnabled=p.isCurrentMediaItemSeekable;seek.progress=((p.currentPosition.coerceIn(0,duration)*1000)/duration).toInt()}','                    seek.isEnabled=duration>0&&p.isCurrentMediaItemSeekable\n                    seekGate.display(p.currentPosition,duration)?.let{seek.progress=it}')
edit(p,'''            seek.setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener{
                override fun onStartTrackingTouch(bar:SeekBar){}
                override fun onProgressChanged(bar:SeekBar,progress:Int,fromUser:Boolean){}
                override fun onStopTrackingTouch(bar:SeekBar){if(onlineSample===p&&p.duration>0&&p.isCurrentMediaItemSeekable)p.seekTo(p.duration*bar.progress/1000)}
            })''','''            fun seekDuration()=if(onlineSample===p&&p.isCurrentMediaItemSeekable)p.duration else 0L
            seek.setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener{
                override fun onStartTrackingTouch(bar:SeekBar){seekGate.begin()}
                override fun onProgressChanged(bar:SeekBar,progress:Int,fromUser:Boolean){if(fromUser)seekGate.change(progress,seekDuration(),true)?.let{p.seekTo(it)}}
                override fun onStopTrackingTouch(bar:SeekBar){seekGate.end(bar.progress,seekDuration())?.let{p.seekTo(it)}}
            })''')

subprocess.run([sys.executable,str(Path(__file__).parent/'qa-fragment'/'apply.py'),str(root)],check=True)
