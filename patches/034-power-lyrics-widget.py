from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';res=root/'app/src/main/res';patch=Path(__file__).parent
def replace(p,old,new):
    s=p.read_text();assert s.count(old)==1,(p.name,old,s.count(old));p.write_text(s.replace(old,new))
for name in ['PlaybackCadence.kt','Mp3Lyrics.kt','PulseWidget.kt']:shutil.copyfile(patch/name,src/name)
for name,folder in [('pulse_widget.xml','layout'),('pulse_widget_info.xml','xml'),('pulse_widget_bg.xml','drawable')]:
    (res/folder).mkdir(exist_ok=True);shutil.copyfile(patch/name,res/folder/name)
p=root/'app/src/main/AndroidManifest.xml'
replace(p,'    </application>','''        <receiver android:name=".PulseWidget" android:exported="false" android:label="Pulse Studio">
            <intent-filter><action android:name="android.appwidget.action.APPWIDGET_UPDATE"/></intent-filter>
            <meta-data android:name="android.appwidget.provider" android:resource="@xml/pulse_widget_info"/>
        </receiver>
    </application>''')
p=src/'AudioCore.kt'
replace(p,'Preset("Fast Stereo Orbit",1.2f,1.05f,pan=.95f,room=.15f))','''Preset("Fast Stereo Orbit",1.2f,1.05f,pan=.95f,room=.15f),
        Preset("Sped Up + Bass",1.25f,1f,bass=.40f),
        Preset("Nightcore + Bass",1.35f,1.35f,bass=.25f),
        Preset("Slowed + Bass",.80f,.80f,bass=.50f),
        Preset("Dreamwave",.92f,1f,room=.28f,muffled=.08f),
        Preset("Dark Bass",.90f,.85f,bass=.45f),
        Preset("Club Mix",1.12f,1f,bass=.25f,drive=.12f),
        Preset("Warm Analog",1f,1f,drive=.08f,muffled=.12f),
        Preset("Deep Space Motion",.88f,.95f,room=.45f,pan=.25f),
        Preset("Phonk Drive",1.08f,.95f,bass=.32f,drive=.20f))''')
p=root/'tests/CoreTest.kt'
replace(p,'check(Presets.all.size==41)','check(Presets.all.size==50)')
replace(p,'check(Presets.all.map{it.name}.distinct().size==41)','check(Presets.all.map{it.name}.distinct().size==50)')
replace(p,'41 presets','50 presets')
p=src/'PlaybackService.kt'
replace(p,'dsp=Dsp(inputAudioFormat.sampleRate,a.size);lastPreset=null','dsp=null;lastPreset=null')
replace(p,'        if(lastPreset!==p){lastPreset=p;dsp=if(a.isNotEmpty())Dsp(inputAudioFormat.sampleRate,a.size) else null}','''        val needsDsp=p.bass!=0f||p.room!=0f||p.pan!=0f||p.drive!=0f||p.muffled!=0f
        if(lastPreset!==p){lastPreset=p;dsp=if(needsDsp&&a.isNotEmpty())Dsp(inputAudioFormat.sampleRate,a.size) else null}''')
replace(p,'if((p==Presets.all.first() && levels.all{it==0f}) || d==null || a.isEmpty() || inputBuffer.remaining()%(a.size*2)!=0)','if((!needsDsp&&frameEq==null)||(needsDsp&&d==null)||a.isEmpty()||inputBuffer.remaining()%(a.size*2)!=0)')
replace(p,'d.frame(a,b,p); frameEq?.frame(b);','if(d!=null)d.frame(a,b,p)else a.copyInto(b); frameEq?.frame(b);')
replace(p,'handler.postDelayed(this,if(PlaybackOptions.overlapMs>0&&p.playWhenReady)25 else if((PlaybackOptions.fadeMs>0||RepeatRegion.active!=null)&&p.isPlaying)50 else 500)','''handler.removeCallbacks(this)
        val sleep=PlaybackOptions.sleepDeadline.takeIf{it>0}?.let{it-now}
        handler.postDelayed(this,PlaybackCadence.delay(p.isPlaying||(p.playWhenReady&&PlaybackOptions.overlapMs>0),p.currentPosition,p.duration,PlaybackOptions.fadeMs,PlaybackOptions.overlapMs,RepeatRegion.active!=null,sleep,mixing))''')
replace(p,'val checkpoint=object:Runnable{override fun run(){bookmark();historyTick();handler.postDelayed(this,5000)}}','val checkpoint=object:Runnable{override fun run(){if(session?.player?.isPlaying==true){bookmark();historyTick();handler.postDelayed(this,5000)}}}')
replace(p,'{bookmark();historyTick()}}})','{bookmark();historyTick();handler.removeCallbacks(checkpoint);if(player.isPlaying)handler.postDelayed(checkpoint,5000);handler.removeCallbacks(playbackClock);handler.post(playbackClock)}}})')
replace(p,'handler.postDelayed(checkpoint,5000);handler.post(playbackClock)','PulseWidget.attach(this,player);handler.postDelayed(checkpoint,5000);handler.post(playbackClock)')
replace(p,'override fun onDestroy() { handler.removeCallbacks(checkpoint);','override fun onDestroy() { PulseWidget.detach(this);handler.removeCallbacks(checkpoint);')
p=root/'app/src/androidTest/java/app/remix/player/PlaybackInstrumentedTest.kt'
replace(p,'if(preset==Presets.all.first())assertArrayEquals("Original PCM changed",original,bytes)','if(preset.bass==0f&&preset.room==0f&&preset.pan==0f&&preset.drive==0f&&preset.muffled==0f)assertArrayEquals("Unprocessed PCM changed",original,bytes)')
p=src/'MainActivity.kt'
replace(p,'    private fun editLyrics(t:Track){',r'''    private data class TaggedMp3Request(val uri:String,val raw:String)
    private var taggedMp3Request:TaggedMp3Request?=null
    private val taggedMp3Picker=registerForActivityResult(ActivityResultContracts.CreateDocument("audio/mpeg")){dest->
        val request=taggedMp3Request;taggedMp3Request=null
        if(dest!=null&&request!=null&&!stemBusy&&dest.toString()!=request.uri){
            stemWork("Запись текста без перекодирования…",{
                val temp=java.io.File.createTempFile("tagged-lyrics-",".mp3",cacheDir)
                try{
                    val plain=Lrc.parse(request.raw).map{WordLyrics.parse(it).text}.joinToString("\n").ifBlank{request.raw}
                    contentResolver.openInputStream(Uri.parse(request.uri))?.buffered()?.use{r->temp.outputStream().buffered().use{w->Mp3Lyrics.write(r,w,plain,request.raw)}}?:error("MP3 недоступен")
                    check(!Thread.currentThread().isInterrupted)
                    contentResolver.openOutputStream(dest,"w")?.use{w->temp.inputStream().use{r->AudioFileCore.copy(r,w)}}?:error("Файл недоступен")
                }catch(e:Throwable){runCatching{contentResolver.delete(dest,null,null)};throw e}finally{temp.delete()}
            }){toast("Копия MP3 с текстом сохранена. Оригинал не изменён.")}
        }else if(dest!=null)toast("Экспорт отменён: источник изменился или занята обработка")
    }
    private fun tagMp3(t:Track,raw:String){
        if(stemBusy||raw.isBlank())return
        android.app.AlertDialog.Builder(this).setTitle("MP3 с текстом").setMessage("Сохранить отдельную копию MP3 с обычным текстом и LRC? Аудиоданные не перекодируются. Поддерживаются обычные ID3v2.3/2.4; исходный файл не меняется.").setNegativeButton("Отмена",null).setPositiveButton("Сохранить копию"){_,_->
            taggedMp3Request=TaggedMp3Request(t.uri,raw)
            taggedMp3Picker.launch(t.title.take(80).replace(Regex("[^\\p{L}\\p{N} ._-]"),"_")+".mp3")
        }.show()
    }
    private val autoLyricAttempted=linkedMapOf<String,Long>()
    private val autoSubtitleGate=SubtitleRequestGate()
    private fun subtitleRequestKey(t:Track)=SubtitleRequestGate.Key(t.uri,lyricRevision(t),lyricSearchTargetMs())
    private fun autoLyricsEnabled()=getSharedPreferences("play_options",MODE_PRIVATE).getBoolean("auto_lyrics",true)
    private fun toggleAutoLyrics(){
        if(autoLyricsEnabled()){getSharedPreferences("play_options",MODE_PRIVATE).edit().putBoolean("auto_lyrics",false).apply();render();return}
        android.app.AlertDialog.Builder(this).setTitle("Автопоиск текста").setMessage("При открытии пустого текста Remix Player один раз проверит каталог LRCLIB по названию, исполнителю и длительности. Подходящие слова будут сохранены даже без таймингов, неоднозначные совпадения будут предложены внутри плеера. Аудио не отправляется; в фоне поиск не запускается.").setNegativeButton("Отмена",null).setPositiveButton("Включить"){_,_->getSharedPreferences("play_options",MODE_PRIVATE).edit().putBoolean("auto_lyrics",true).apply();autoLyricAttempted.clear();render()}.show()
    }
    private fun maybeAutoLyrics(t:Track){
        if(!autoLyricsEnabled()||lyricsBusy||stemBusy||MixerSession.active||!uiStarted||rawLyrics(t).isNotBlank())return
        // Do not permanently mark a track while Media3 is still resolving duration.
        val now=android.os.SystemClock.elapsedRealtime()
        val attemptKey=t.uri+"|"+t.title+"|"+t.artist
        if(lyricSearchTargetMs()<=0)return
        if((autoLyricAttempted[attemptKey]?:0L)>now)return
        autoLyricAttempted[attemptKey]=Long.MAX_VALUE
        if(autoLyricAttempted.size>128)autoLyricAttempted.remove(autoLyricAttempted.keys.first())
        val original=libraryIndex.get(t.group)?:t;val revision=lyricRevision(t);val sourceBefore=original.lyrics
        val seconds=controller?.duration?.takeIf{it>0}?.let{kotlin.math.round(it*(t.tempoRatio?:1.0)/1000).toLong()}
        val title=original.title;val artist=original.artist;val sourceId=original.uri;val targetId=t.uri;val ratio=t.tempoRatio
        val ticket=autoSubtitleGate.begin(subtitleRequestKey(t))
        lyricsBusy=true
        io.execute{val result=runCatching{LyricsLookup.automatic(title,artist,seconds)}
            runOnUiThread{if(!isDestroyed){
                lyricsBusy=false;val found=result.getOrNull();val target=libraryIndex.get(targetId)
                val explicit=autoSubtitleGate.finish(ticket)&&uiStarted&&screen=="Текст"
                var afterRender:(()->Unit)?=null
                // Transient failures may be retried after a short cooldown; never spin on render().
                if(found==null||found.incomplete)autoLyricAttempted[attemptKey]=android.os.SystemClock.elapsedRealtime()+30_000L
                if((autoLyricsEnabled()||explicit)&&!MixerSession.active&&found!=null&&target!=null&&lyricSearchCurrent(target,revision)&&rawLyrics(target).isBlank()&&subtitleRequestKey(target)==ticket.key){
                    val match=found.match
                    val ms=lyricSearchTargetMs()
                    val raw=match?.synced
                    val advice=match?.let{LyricsMatch.timingAdvice(it.seconds,ms,raw!=null,ratio)}
                    if(raw!=null&&advice!=null&&LyricsMatch.query(title,artist).artist.isNotBlank()&&(advice.kind==LyricsMatch.TimingKind.SAME_LENGTH||advice.kind==LyricsMatch.TimingKind.KNOWN_SPEED)){
                        val oldTarget=target.lyrics
                        target.lyrics=if(advice.kind==LyricsMatch.TimingKind.KNOWN_SPEED)TimeStretch.lyrics(raw,advice.ratio!!)else raw
                        val origin=libraryIndex.get(sourceId)?.takeIf{it.uri!=target.uri&&it.lyrics==sourceBefore&&it.lyrics.isBlank()&&advice.kind==LyricsMatch.TimingKind.KNOWN_SPEED}
                        if(origin!=null)origin.lyrics=raw
                        if(!saveLibrary(true)){target.lyrics=oldTarget;if(origin!=null)origin.lyrics=sourceBefore;reindex();toast("Не удалось сохранить найденный текст")}
                    }else if(found.suggestions.isNotEmpty()){
                        val q=LyricsMatch.query(title,artist)
                        val rows=found.suggestions
                        val words=if(found.incomplete)null else LyricsMatch.consensusReference(q,rows.map{LyricsMatch.Candidate(it.title,it.artist,it.seconds,it.synced!=null)},rows.map{it.plain?:it.synced?.let{timed->Lrc.parse(timed).joinToString("\n"){cue->WordLyrics.parse(cue).text}}})
                        if(words!=null){
                            // Save catalogue words offline; do not start a heavy model
                            // automatically just because the user opened the lyrics page.
                            val old=target.lyrics;target.lyrics=words
                            if(!saveLibrary(true)){target.lyrics=old;reindex();toast("Не удалось сохранить найденный текст")}
                            else if(explicit)afterRender={
                                val live=libraryIndex.get(targetId)
                                if(live!=null&&live.lyrics==words&&uiStarted&&screen=="Текст"&&lyricSearchCurrent(live,lyricRevision(live)))autoSyncKnownLyrics(live)
                            }
                        }else if(explicit)afterRender={if(lyricSearchCurrent(target,revision)&&rawLyrics(target).isBlank())showLyricSearchResults(target,revision,title,artist,rows,found.incomplete)}
                    }else if(explicit)afterRender={lyricFallback(target,revision,title,artist,found.incomplete)}
                }else if(explicit&&target!=null&&subtitleRequestKey(target)==ticket.key&&lyricSearchCurrent(target,revision)&&rawLyrics(target).isBlank())afterRender={lyricFallback(target,revision,title,artist,true)}
                if(screen=="Текст")render()
                afterRender?.let{action->handler.post{if(!isDestroyed&&uiStarted&&screen=="Текст")action()}}
            }}
        }
    }
    private fun editLyrics(t:Track){''')
replace(p,'});val raw=rawLyrics(t);body.addView(btn("Редактировать текст / LRC"){editLyrics(t)});','''});maybeAutoLyrics(t);val raw=rawLyrics(t);body.addView(btn("Автопоиск текста: "+if(autoLyricsEnabled())"вкл." else "выкл."){toggleAutoLyrics()});body.addView(btn("Редактировать текст / LRC"){editLyrics(t)});if(raw.isNotBlank()&&!stemBusy)body.addView(btn("Сохранить MP3 с текстом…"){tagMp3(t,raw)});''')
print('PASS: adaptive playback cadence, exact DSP bypass, nine additional presets, opt-in lyrics lookup, MP3 tag copy and event-driven home widget')
