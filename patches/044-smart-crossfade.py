from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player'
def edit(name,a,b):
    p=src/name;s=p.read_text();assert s.count(a)==1,(name,a[:120],s.count(a));p.write_text(s.replace(a,b))
shutil.copyfile(Path(__file__).parent/'SmartCrossfade.kt',src/'SmartCrossfade.kt')
# Missing preference means fresh/default settings. Explicit off stays off, including upgrades.
edit('PlaybackService.kt','getLong("overlap_ms",0).takeIf{it in 1000..8000}?:0L','getLong("overlap_ms",SmartCrossfade.DEFAULT_MS).takeIf{it in 1000..8000}?:0L')
edit('PlaybackService.kt','overlap?.tick(PlaybackOptions.overlapMs,eligible)','overlap?.tick(PlaybackOptions.overlapMs,eligible,getSharedPreferences("play_options",MODE_PRIVATE).let{prefs->SmartCrossfade.enabled(if(prefs.contains("smart_overlap"))prefs.getBoolean("smart_overlap",false)else null,prefs.contains("overlap_ms"))})')
edit('LiveOverlap.kt','fun tick(requested:Long,eligible:Boolean):Boolean','fun tick(requested:Long,eligible:Boolean,smart:Boolean=false):Boolean')
edit('LiveOverlap.kt','val planned=OverlapCore.window(duration,p.duration,requested)','val effective=if(smart)SmartCrossfade.duration(duration,p.duration,requested) else requested\n        val planned=OverlapCore.window(duration,p.duration,effective)')
# No additional permanent buttons: smart/normal/off are one menu.
p=src/'MainActivity.kt';s=p.read_text()
a=s.index('    private fun liveTransitionMenu(){');b=s.index('    private fun bindArtworkSwipe(',a)
s=s[:a]+r'''    private fun liveTransitionMenu(){
        val fades=listOf(0L,1000L,2000L,3000L,5000L)
        val overlaps=listOf(1000L,2000L,3000L,5000L,8000L)
        val prefs=getSharedPreferences("play_options",MODE_PRIVATE)
        fun display(v:Long)=if(v==0L)"выкл." else (v/1000).toString()+" с"
        val smart=SmartCrossfade.enabled(if(prefs.contains("smart_overlap"))prefs.getBoolean("smart_overlap",false)else null,prefs.contains("overlap_ms"))
        val mode=if(PlaybackOptions.overlapMs==0L)"выкл." else if(smart)"авто" else display(PlaybackOptions.overlapMs)
        fun select(ms:Long,automatic:Boolean){
            PlaybackOptions.overlapMs=ms
            prefs.edit().putLong("overlap_ms",ms).putBoolean("smart_overlap",automatic).apply()
            liveTransitionMenu()
        }
        sheet("Плавные переходы","Умный режим выбирает длину наложения по длительности песен. При несовместимых эффектах или сбое декодера наложение пропускается. BPM и тональность доступны в отдельном DJ-миксе.",listOf(
            "Crossfade · "+mode to {
                sheet("Crossfade",actions=listOf<Pair<String,()->Unit>>(
                    ((if(smart&&PlaybackOptions.overlapMs>0)"✓ " else "")+"Умный · авто") to {select(SmartCrossfade.DEFAULT_MS,true)},
                    ((if(PlaybackOptions.overlapMs==0L)"✓ " else "")+"Выключено") to {select(0L,false)}
                )+overlaps.map{v->((if(!smart&&v==PlaybackOptions.overlapMs)"✓ " else "")+display(v)) to {select(v,false)}})
            },
            "Затухание · "+display(PlaybackOptions.fadeMs) to {
                sheet("Затухание",actions=fades.map{v->((if(v==PlaybackOptions.fadeMs)"✓ " else "")+display(v)) to {PlaybackOptions.fadeMs=v;prefs.edit().putLong("fade_ms",v).apply();liveTransitionMenu()}})
            }
        ))
    }
'''+s[b:]
# Explicitly use themed builder for all app-owned legacy dialogs.
s=s.replace('android.app.AlertDialog.Builder(this)','android.app.AlertDialog.Builder(this,R.style.RemixAlert)')
# Add top-level quick presets with common alternatives, no additional persistent screen controls.
old='val names=listOf("Оригинал","Sped Up","Sped Up + Reverb","Nightcore","Nightcore Reverb","Slowed + Reverb")'
assert s.count(old)==1
s=s.replace(old,'val names=listOf("Оригинал","Sped Up","Nightcore","Slowed + Reverb","Sped Up + Reverb","Nightcore Reverb","8D","Echo")')
# Real-time presets must not reconstruct the player view or restart the queue.
a=s.index('    private fun quickPresetSheet(){');b=s.index('    private fun transitionMenu(){',a)
part=s[a:b]
assert part.count('if(current()!=null&&!MixerSession.active){applyPreset(preset);render()};Unit')==2
part=part.replace('val names=listOf(','val trackId=current()?.uri\n        val names=listOf(',1).replace('val entries=(Presets.all+customPresets)','val trackId=current()?.uri\n        val entries=(Presets.all+customPresets)',1)
part=part.replace('if(current()!=null&&!MixerSession.active){applyPreset(preset);render()};Unit','if(trackId!=null&&current()?.uri==trackId&&!MixerSession.active){applyPreset(preset);syncWave()}else toast("Композиция изменилась");Unit')
s=s[:a]+part+s[b:]
# Group existing settings views and retain each listener/state. Busy controls remain visible.
assert s.count('"Настройки"->settingsScreen()')==1
s=s.replace('"Настройки"->settingsScreen()','"Настройки"->{settingsScreen();groupSettings()}')
anchor='    private fun settingsScreen(){'
assert s.count(anchor)==1
s=s.replace(anchor,r'''    private var settingsPage:String?=null
    private fun groupSettings(){
        if(stemBusy&&settingsPage==null)return
        val views=(0 until body.childCount).map{body.getChildAt(it)}
        fun text(v:View)= (v as? TextView)?.text?.toString().orEmpty()
        val backup=views.indexOfFirst{it===backupStatus}
        val models=views.indexOfFirst{text(it)=="Модели на устройстве"}
        val storage=views.indexOfFirst{text(it).startsWith("Найти неиспользуемые WAV")}
        if(backup<0||models<=backup||storage<=models)return
        val tail=views.indexOfFirst{text(it)=="← Музыка"}.takeIf{it>storage}?:views.size
        val groups=listOf(
            Triple("Импорт и экспорт","Создание и восстановление архива",views.subList(backup,models)),
            Triple("Модели и нейросети","Тексты песен, вокал, жанры и похожая музыка",views.subList(models,storage)),
            Triple("Хранилище и кеш","Файлы, объём и очистка",views.subList(storage,tail))
        )
        val page=settingsPage
        if(page!=null){
            val chosen=groups.firstOrNull{it.first==page}
            if(chosen==null){settingsPage=null;render();return}
            body.removeAllViews()
            body.addView(iconButton(R.drawable.remix_back,"Назад к настройкам"){settingsPage=null;render();mainScroll.post{mainScroll.scrollTo(0,0)}})
            heading(chosen.first)
            body.addView(label(chosen.second,14,muted))
            for(view in chosen.third){
                if(page=="Модели и нейросети"&&view is TextView){
                    val old=view.text.toString()
                    val readable=when{
                        old=="Модели на устройстве"->"Нейросети на устройстве"
                        old.startsWith("Whisper ·") -> "Распознавание текста песни · "+old.substringAfter(" · ")
                        old.startsWith("MERT:")->"Похожая музыка: "+old.substringAfter(":").trim()
                        old=="Импорт / замена MERT ONNX"->"Установить модель похожей музыки из файла"
                        old=="Каталог моделей · скачать"->"Скачать модели"
                        old.startsWith("Разделение ONNX:")->"Разделение голоса и инструментов: "+old.substringAfter(":").trim()
                        old=="Импорт ONNX-модели"->"Установить модель разделения из файла"
                        old=="Скачать ONNX по ссылке и SHA-256"->"Скачать модель по ссылке (для опытных)"
                        old.startsWith("AST:")->"Определение жанра: "+old.substringAfter(":").trim()
                        old.startsWith("Vosk:")->"Распознавание речи (резерв): "+old.substringAfter(":").trim()
                        old=="Импорт / замена Vosk ZIP"->"Установить резервную модель из файла"
                        else->old
                    }
                    if(old!=readable)view.text=readable
                }
                body.addView(view)
            }
            return
        }
        for(i in views.lastIndex downTo backup)body.removeView(views[i])
        for((name,summary,_) in groups){
            val toggle=row().apply{
                background=rounded(surface,14);minimumHeight=dp(64);gravity=Gravity.CENTER_VERTICAL
                setPadding(dp(14),dp(8),dp(12),dp(8));isClickable=true;isFocusable=true
            }
            val titles=column();titles.addView(label(name,16,Color.WHITE,true));titles.addView(label(summary,12,muted))
            toggle.addView(titles,weight())
            val glyph=ImageView(this).apply{setImageResource(R.drawable.remix_chevron);setColorFilter(muted);importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO}
            toggle.addView(glyph,LinearLayout.LayoutParams(dp(24),dp(24)))
            toggle.contentDescription=name
            toggle.setOnClickListener{settingsPage=name;render();mainScroll.post{mainScroll.scrollTo(0,0)}}
            body.addView(toggle,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(8)})
        }
    }
    private fun settingsScreen(){''',1)
p.write_text(s)
print("PASS: default-on adaptive overlap, explicit off preserved, themed legacy dialogs and quick presets")

# QA43: keep expensive waveform checks tied to geometry changes, not playback frames.
edit('WaveSeekBar.kt','private var geometryDirty=true','''private var geometryDirty=true
    private var incompleteWave=false
    internal var geometryBuildCount=0
        private set''')
edit('WaveSeekBar.kt','        geometry.reset()','''        geometry.reset()
        geometryBuildCount++
        incompleteWave=readyBins<values.size||values.any{!it.isFinite()}''')
edit('WaveSeekBar.kt','if(readyBins<values.size||values.any{!it.isFinite()}){','if(incompleteWave){')
# Decoder hot loop: no temporary List allocation for every PCM buffer.
edit('WaveReader.kt','encoding !in listOf(AudioFormat.ENCODING_PCM_16BIT,AudioFormat.ENCODING_PCM_FLOAT)','(encoding!=AudioFormat.ENCODING_PCM_16BIT&&encoding!=AudioFormat.ENCODING_PCM_FLOAT)')
# Progress listener already invalidates the native waveform on changed progress.
edit('MainActivity.kt','if(seek.progress!=progress){seek.progress=progress;seek.invalidate()}','if(seek.progress!=progress)seek.progress=progress')
# Capture handoff failure context without logging on every playback tick.
edit('LiveOverlap.kt','if(!queueMatches()){abort(true);return false}\n            val elapsed=now-handoffAt','if(!queueMatches()){debug("handoff queue changed");abort(true);return false}\n            val elapsed=now-handoffAt')
edit('LiveOverlap.kt','if(!correctItem||!queueMatches()||!main.playWhenReady)return','if(!correctItem||!queueMatches()||!main.playWhenReady){debug("handoff correction blocked item="+correctItem+" ready="+main.playWhenReady);return}')
edit('LiveOverlap.kt','HandoffGuard.Action.CUT_FORWARD->{forward();abort(false);return false}','HandoffGuard.Action.CUT_FORWARD->{debug("handoff timeout forward main="+main.currentPosition+" preview="+p.currentPosition+" ready="+previewReady);forward();abort(false);return false}')
edit('LiveOverlap.kt','HandoffGuard.Action.CUT->{abort(false);return false}','HandoffGuard.Action.CUT->{debug("handoff cut main="+main.currentPosition+" preview="+p.currentPosition+" ready="+previewReady);abort(false);return false}')
# Keep the original playback acceptance test intact; add a native rendering regression.
qa=root/'app/src/androidTest/java/app/remix/player/PlaybackInstrumentedTest.kt'
q=qa.read_text()
anchor='    @Test fun localPlaybackSeekQueueAndPause(){'
assert q.count(anchor)==1
q=q.replace(anchor,r'''    @Test fun waveformGeometryIsReusedDuringPlayback(){
        val inst=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation()
        inst.runOnMainSync{
            val view=WaveSeekBar(inst.targetContext)
            view.max=1000
            val w=600;val h=96
            view.measure(android.view.View.MeasureSpec.makeMeasureSpec(w,android.view.View.MeasureSpec.EXACTLY),android.view.View.MeasureSpec.makeMeasureSpec(h,android.view.View.MeasureSpec.EXACTLY))
            view.layout(0,0,w,h)
            val bitmap=android.graphics.Bitmap.createBitmap(w,h,android.graphics.Bitmap.Config.ARGB_8888)
            val canvas=android.graphics.Canvas(bitmap)
            try{
                val full=FloatArray(160){.5f}
                view.setWaveform(full);view.draw(canvas)
                val initial=view.geometryBuildCount
                org.junit.Assert.assertEquals(1,initial)
                repeat(120){i->view.progress=i*8;view.draw(canvas)}
                org.junit.Assert.assertEquals(initial,view.geometryBuildCount)
                val partial=FloatArray(160){if(it<80).5f else Float.NaN}
                view.setWaveformPreview(partial,80);view.draw(canvas)
                org.junit.Assert.assertEquals(initial+1,view.geometryBuildCount)
                repeat(120){i->view.progress=i*8;view.draw(canvas)}
                org.junit.Assert.assertEquals(initial+1,view.geometryBuildCount)
                view.setWaveform(full);view.draw(canvas)
                org.junit.Assert.assertEquals(initial+2,view.geometryBuildCount)
            }finally{bitmap.recycle()}
        }
    }
'''+anchor)
qa.write_text(q)
print("PASS: cache waveform completeness with geometry; avoid duplicate invalidation and PCM buffer list allocation; handoff diagnostics and rendering regression installed")

# QA46: thermal-aware Whisper workers, preserving all model and decode accuracy settings.
# Add to existing pure Kotlin spec so the established JVM regression compiles it.
edit('WhisperModelSpec.kt','    val maxBytes get()=models.maxOf{it.size}',r'''    fun whisperWorkerCount(cores:Int,powerSave:Boolean,thermalStatus:Int):Int {
        val thermalCap=when(thermalStatus){2->2;3,4,5,6->1;else->4}
        return minOf(cores.coerceIn(1,4),thermalCap,if(powerSave)2 else 4)
    }
    val maxBytes get()=models.maxOf{it.size}''')
edit('WhisperLocal.kt','Runtime.getRuntime().availableProcessors().coerceIn(1,4),beam,','whisperWorkerCount(c),beam,')
edit('WhisperLocal.kt','    private fun transcribeFile(',r'''    private fun whisperWorkerCount(c:Context):Int {
        val pm=c.getSystemService(android.content.Context.POWER_SERVICE) as? android.os.PowerManager
        val save=runCatching{pm?.isPowerSaveMode?:false}.getOrDefault(false)
        val thermal=if(android.os.Build.VERSION.SDK_INT>=29&&pm!=null)runCatching{pm.currentThermalStatus}.getOrDefault(-1) else -1
        return WhisperModelSpec.whisperWorkerCount(Runtime.getRuntime().availableProcessors(),save,thermal)
    }
    private fun transcribeFile(''')
test=root/'tests/WhisperModel62Test.kt'
q=test.read_text()
anchor='    check(WhisperModelSpec.musicOptions(base,Long.MAX_VALUE,true,Long.MAX_VALUE).isEmpty())'
assert q.count(anchor)==1
test.write_text(q.replace(anchor,anchor+r'''
    for(cores in -16..256)for(save in listOf(false,true))for(thermal in -2..8){
        val expected=minOf(cores.coerceIn(1,4),if(save)2 else 4,when(thermal){2->2;3,4,5,6->1;else->4})
        check(WhisperModelSpec.whisperWorkerCount(cores,save,thermal)==expected)
    }
    check(WhisperModelSpec.whisperWorkerCount(8,false,0)==4)
    check(WhisperModelSpec.whisperWorkerCount(8,true,0)==2)
    check(WhisperModelSpec.whisperWorkerCount(8,false,3)==1)
'''))
print('PASS: adaptive Whisper worker ceiling; no new services or model/decode gate changes')

# QA46: coalesce previews when the UI thread is busy, preserving the exact final result.
waveBins=src/'WaveBins.kt'
waveBins.write_text(waveBins.read_text()+r'''
/** One pending preview per decoder job. An offer returns true only when UI scheduling is needed. */
internal class WavePreviewMailbox {
    private val latest=java.util.concurrent.atomic.AtomicReference<Pair<FloatArray,Int>?>(null)
    fun offer(values:FloatArray,ready:Int):Boolean = latest.getAndSet(values to ready)==null
    fun take():Pair<FloatArray,Int>? = latest.getAndSet(null)
}
''')
edit('MainActivity.kt',r'''            val result=runCatching{WaveDiskCache.readOrDecode(app,Uri.parse(uri)){values,ready->
                if(!Thread.currentThread().isInterrupted)runOnUiThread{
                    if(stillVisible())bar.setWaveformPreview(values,ready)
                }
            }}.getOrNull()''',r'''            val mailbox=WavePreviewMailbox()
            val result=runCatching{WaveDiskCache.readOrDecode(app,Uri.parse(uri)){values,ready->
                if(!Thread.currentThread().isInterrupted&&mailbox.offer(values,ready))runOnUiThread{
                    val pending=mailbox.take()
                    if(pending!=null&&stillVisible())bar.setWaveformPreview(pending.first,pending.second)
                }
            }}.getOrNull()''')
(root/'app/src/main/res/drawable'/'session_speed_08.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M1.50,2.00h1.72v1.94h-1.72Z M3.41,2.00h1.72v1.94h-1.72Z M5.32,2.00h1.72v1.94h-1.72Z M1.50,4.15h1.72v1.94h-1.72Z M5.32,4.15h1.72v1.94h-1.72Z M1.50,6.30h1.72v1.94h-1.72Z M5.32,6.30h1.72v1.94h-1.72Z M1.50,8.45h1.72v1.94h-1.72Z M5.32,8.45h1.72v1.94h-1.72Z M1.50,10.60h1.72v1.94h-1.72Z M3.41,10.60h1.72v1.94h-1.72Z M5.32,10.60h1.72v1.94h-1.72Z M11.05,10.60h1.72v1.94h-1.72Z M16.77,2.00h1.72v1.94h-1.72Z M18.68,2.00h1.72v1.94h-1.72Z M20.59,2.00h1.72v1.94h-1.72Z M16.77,4.15h1.72v1.94h-1.72Z M20.59,4.15h1.72v1.94h-1.72Z M16.77,6.30h1.72v1.94h-1.72Z M18.68,6.30h1.72v1.94h-1.72Z M20.59,6.30h1.72v1.94h-1.72Z M16.77,8.45h1.72v1.94h-1.72Z M20.59,8.45h1.72v1.94h-1.72Z M16.77,10.60h1.72v1.94h-1.72Z M18.68,10.60h1.72v1.94h-1.72Z M20.59,10.60h1.72v1.94h-1.72Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_speed_1.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M11.00,2.00h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M11.00,4.15h1.80v1.94h-1.80Z M11.00,6.30h1.80v1.94h-1.80Z M11.00,8.45h1.80v1.94h-1.80Z M9.00,10.60h1.80v1.94h-1.80Z M11.00,10.60h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_speed_125.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M2.90,2.00h1.26v1.94h-1.26Z M1.50,4.15h1.26v1.94h-1.26Z M2.90,4.15h1.26v1.94h-1.26Z M2.90,6.30h1.26v1.94h-1.26Z M2.90,8.45h1.26v1.94h-1.26Z M1.50,10.60h1.26v1.94h-1.26Z M2.90,10.60h1.26v1.94h-1.26Z M4.30,10.60h1.26v1.94h-1.26Z M8.50,10.60h1.26v1.94h-1.26Z M12.70,2.00h1.26v1.94h-1.26Z M14.10,2.00h1.26v1.94h-1.26Z M15.50,2.00h1.26v1.94h-1.26Z M15.50,4.15h1.26v1.94h-1.26Z M12.70,6.30h1.26v1.94h-1.26Z M14.10,6.30h1.26v1.94h-1.26Z M15.50,6.30h1.26v1.94h-1.26Z M12.70,8.45h1.26v1.94h-1.26Z M12.70,10.60h1.26v1.94h-1.26Z M14.10,10.60h1.26v1.94h-1.26Z M15.50,10.60h1.26v1.94h-1.26Z M18.30,2.00h1.26v1.94h-1.26Z M19.70,2.00h1.26v1.94h-1.26Z M21.10,2.00h1.26v1.94h-1.26Z M18.30,4.15h1.26v1.94h-1.26Z M18.30,6.30h1.26v1.94h-1.26Z M19.70,6.30h1.26v1.94h-1.26Z M21.10,6.30h1.26v1.94h-1.26Z M21.10,8.45h1.26v1.94h-1.26Z M18.30,10.60h1.26v1.94h-1.26Z M19.70,10.60h1.26v1.94h-1.26Z M21.10,10.60h1.26v1.94h-1.26Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_speed_15.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M3.41,2.00h1.72v1.94h-1.72Z M1.50,4.15h1.72v1.94h-1.72Z M3.41,4.15h1.72v1.94h-1.72Z M3.41,6.30h1.72v1.94h-1.72Z M3.41,8.45h1.72v1.94h-1.72Z M1.50,10.60h1.72v1.94h-1.72Z M3.41,10.60h1.72v1.94h-1.72Z M5.32,10.60h1.72v1.94h-1.72Z M11.05,10.60h1.72v1.94h-1.72Z M16.77,2.00h1.72v1.94h-1.72Z M18.68,2.00h1.72v1.94h-1.72Z M20.59,2.00h1.72v1.94h-1.72Z M16.77,4.15h1.72v1.94h-1.72Z M16.77,6.30h1.72v1.94h-1.72Z M18.68,6.30h1.72v1.94h-1.72Z M20.59,6.30h1.72v1.94h-1.72Z M20.59,8.45h1.72v1.94h-1.72Z M16.77,10.60h1.72v1.94h-1.72Z M18.68,10.60h1.72v1.94h-1.72Z M20.59,10.60h1.72v1.94h-1.72Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_org.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M1.50,2.00h1.72v1.94h-1.72Z M3.41,2.00h1.72v1.94h-1.72Z M5.32,2.00h1.72v1.94h-1.72Z M1.50,4.15h1.72v1.94h-1.72Z M5.32,4.15h1.72v1.94h-1.72Z M1.50,6.30h1.72v1.94h-1.72Z M5.32,6.30h1.72v1.94h-1.72Z M1.50,8.45h1.72v1.94h-1.72Z M5.32,8.45h1.72v1.94h-1.72Z M1.50,10.60h1.72v1.94h-1.72Z M3.41,10.60h1.72v1.94h-1.72Z M5.32,10.60h1.72v1.94h-1.72Z M9.14,2.00h1.72v1.94h-1.72Z M11.05,2.00h1.72v1.94h-1.72Z M9.14,4.15h1.72v1.94h-1.72Z M12.95,4.15h1.72v1.94h-1.72Z M9.14,6.30h1.72v1.94h-1.72Z M11.05,6.30h1.72v1.94h-1.72Z M9.14,8.45h1.72v1.94h-1.72Z M12.95,8.45h1.72v1.94h-1.72Z M9.14,10.60h1.72v1.94h-1.72Z M12.95,10.60h1.72v1.94h-1.72Z M16.77,2.00h1.72v1.94h-1.72Z M18.68,2.00h1.72v1.94h-1.72Z M20.59,2.00h1.72v1.94h-1.72Z M16.77,4.15h1.72v1.94h-1.72Z M16.77,6.30h1.72v1.94h-1.72Z M20.59,6.30h1.72v1.94h-1.72Z M16.77,8.45h1.72v1.94h-1.72Z M20.59,8.45h1.72v1.94h-1.72Z M16.77,10.60h1.72v1.94h-1.72Z M18.68,10.60h1.72v1.94h-1.72Z M20.59,10.60h1.72v1.94h-1.72Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_up.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M9.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M9.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M9.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M7.00,10.60h1.80v1.94h-1.80Z M9.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M15.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M17.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M15.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_nc.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M9.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M7.00,4.15h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M7.00,6.30h1.80v1.94h-1.80Z M9.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M7.00,8.45h1.80v1.94h-1.80Z M9.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M9.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M15.00,2.00h1.80v1.94h-1.80Z M17.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M15.00,10.60h1.80v1.94h-1.80Z M17.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_sr.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M7.00,2.00h1.80v1.94h-1.80Z M9.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M7.00,6.30h1.80v1.94h-1.80Z M9.00,6.30h1.80v1.94h-1.80Z M9.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M7.00,10.60h1.80v1.94h-1.80Z M9.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M15.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M17.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M15.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M17.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M17.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_dw.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M7.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M9.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M9.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M7.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M17.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M17.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M15.00,6.30h1.80v1.94h-1.80Z M17.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M15.00,8.45h1.80v1.94h-1.80Z M17.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M17.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_db.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M7.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M9.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M9.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M7.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M15.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M17.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M15.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M17.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M15.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_cl.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M7.00,2.00h1.80v1.94h-1.80Z M9.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M7.00,10.60h1.80v1.94h-1.80Z M9.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M15.00,10.60h1.80v1.94h-1.80Z M17.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_wa.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M9.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M7.00,6.30h1.80v1.94h-1.80Z M9.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M7.00,8.45h1.80v1.94h-1.80Z M9.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M9.00,10.60h1.80v1.94h-1.80Z M15.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M17.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M15.00,6.30h1.80v1.94h-1.80Z M17.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M17.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M17.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_ds.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M7.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M9.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M9.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M7.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M15.00,2.00h1.80v1.94h-1.80Z M17.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M15.00,6.30h1.80v1.94h-1.80Z M17.00,6.30h1.80v1.94h-1.80Z M17.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M15.00,10.60h1.80v1.94h-1.80Z M17.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_ph.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M7.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M7.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M17.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M17.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M15.00,6.30h1.80v1.94h-1.80Z M17.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M17.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M17.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_ur.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M9.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M9.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M9.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M7.00,10.60h1.80v1.94h-1.80Z M9.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M15.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M17.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M15.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M17.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M17.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
(root/'app/src/main/res/drawable'/'session_fx_nr.xml').write_text("<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"24dp\" android:height=\"24dp\" android:viewportWidth=\"24\" android:viewportHeight=\"24\"><path android:fillColor=\"#FFFFFFFF\" android:pathData=\"M5.00,2.00h1.80v1.94h-1.80Z M9.00,2.00h1.80v1.94h-1.80Z M5.00,4.15h1.80v1.94h-1.80Z M7.00,4.15h1.80v1.94h-1.80Z M9.00,4.15h1.80v1.94h-1.80Z M5.00,6.30h1.80v1.94h-1.80Z M7.00,6.30h1.80v1.94h-1.80Z M9.00,6.30h1.80v1.94h-1.80Z M5.00,8.45h1.80v1.94h-1.80Z M7.00,8.45h1.80v1.94h-1.80Z M9.00,8.45h1.80v1.94h-1.80Z M5.00,10.60h1.80v1.94h-1.80Z M9.00,10.60h1.80v1.94h-1.80Z M13.00,2.00h1.80v1.94h-1.80Z M15.00,2.00h1.80v1.94h-1.80Z M13.00,4.15h1.80v1.94h-1.80Z M17.00,4.15h1.80v1.94h-1.80Z M13.00,6.30h1.80v1.94h-1.80Z M15.00,6.30h1.80v1.94h-1.80Z M13.00,8.45h1.80v1.94h-1.80Z M17.00,8.45h1.80v1.94h-1.80Z M13.00,10.60h1.80v1.94h-1.80Z M17.00,10.60h1.80v1.94h-1.80Z\"/><path android:fillColor=\"#00000000\" android:strokeColor=\"#FFFFFFFF\" android:strokeWidth=\"1.7\" android:strokeLineCap=\"round\" android:strokeLineJoin=\"round\" android:pathData=\"M6,19 H18 M15,16 L18,19 L15,22\"/></vector>")
q=qa.read_text()
anchor='    @Test fun waveformGeometryIsReusedDuringPlayback(){'
assert q.count(anchor)==1
qa.write_text(q.replace(anchor,r'''    @Test fun waveformMailboxRetainsOnlyNewestPendingPreview(){
        val box=WavePreviewMailbox()
        org.junit.Assert.assertNull(box.take())
        for(i in 1..10000){
            org.junit.Assert.assertEquals(i==1,box.offer(floatArrayOf(i.toFloat()),i))
        }
        org.junit.Assert.assertEquals(10000,box.take()!!.second)
        org.junit.Assert.assertNull(box.take())
        org.junit.Assert.assertTrue(box.offer(floatArrayOf(.5f),80))
        org.junit.Assert.assertEquals(80,box.take()!!.second)
    }
'''+anchor))
print('PASS: bounded pending waveform preview and exact final disk cache retained')

# QA46: bound cancellation latency inside large PCM buffers without changing exact peaks.
edit('WaveBins.kt','        require(channels in 1..8&&ptsUs in -900_000_000L..1_000_000_000L)','        require(channels in 1..8&&ptsUs in -900_000_000L..1_000_000_000L)\n        if(Thread.currentThread().isInterrupted)throw InterruptedException("Waveform cancelled")')
edit('WaveBins.kt','            val n=minOf(remaining.toLong(),boundary-frame,total-frame).toInt()','            if(Thread.currentThread().isInterrupted)throw InterruptedException("Waveform cancelled")\n            val n=minOf(remaining.toLong(),boundary-frame,total-frame,8192L/channels).toInt()')
q=qa.read_text()
anchor='    @Test fun waveformMailboxRetainsOnlyNewestPendingPreview(){'
assert q.count(anchor)==1
qa.write_text(q.replace(anchor,r'''    @Test fun waveformCancellationStopsBeforeReading(){
        for(channels in 1..8)for(floatPcm in listOf(false,true)){
            val buffer=java.nio.ByteBuffer.allocate(channels*if(floatPcm)4 else 2)
            Thread.currentThread().interrupt()
            try{
                val error=runCatching{WaveBins(1_000_000,48000).add(buffer,channels,floatPcm,0)}.exceptionOrNull()
                org.junit.Assert.assertTrue(error is InterruptedException)
                org.junit.Assert.assertEquals(0,buffer.position())
            }finally{Thread.interrupted()}
        }
    }
'''+anchor))
print('PASS: PCM processing chunks bounded to 8192 samples between cancellation checks')


# QA46: system media notification actions share the existing playback service/session.
# Do not silently replace an existing callback or a different session configuration.
# The original archive contains a local-content URI validator inside the anonymous callback.
# Extend that callback, preserving its original implementation and session activity.
service=src/'PlaybackService.kt'
service_text=service.read_text()
old_session='MediaSession.Builder(this,player).setSessionActivity(open).setCallback(object: MediaSession.Callback {'
new_session='MediaSession.Builder(this,player).setSessionActivity(open).setCustomLayout(SystemMediaControls.buttons()).setCallback(object: SystemMediaControls(this@PlaybackService) {'
assert service_text.count(old_session)==1,('original session builder',service_text.count(old_session))
assert 'Only local content URIs' in service_text,'original local URI validation missing'
service.write_text(service_text.replace(old_session,new_session))
(src/'SystemMediaControls.kt').write_text(r'''
package app.remix.player

import android.content.Context
import android.os.Bundle
import androidx.media3.common.PlaybackParameters
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.session.CommandButton
import androidx.media3.session.MediaSession
import androidx.media3.session.SessionCommand
import androidx.media3.session.SessionResult
import androidx.media3.session.SessionError
import com.google.common.util.concurrent.Futures
import com.google.common.util.concurrent.ListenableFuture

/** Global transport actions: operate on the currently selected song, never launch another service. */
internal object SystemMediaPolicy {
    private val speeds=listOf(.8f,1f,1.25f,1.5f)
    private val effects=listOf("Оригинал","Sped Up","Nightcore","Slowed + Reverb","Dreamwave","Dark Bass","Club Mix","Warm Analog","Deep Space Motion","Phonk Drive","Sped Up + Reverb","Nightcore Reverb")
    fun nextSpeed(current:Float):Float{
        val i=speeds.indexOfFirst{kotlin.math.abs(it-current)<.001f}
        return if(i<0)1f else speeds[(i+1)%speeds.size]
    }
    fun nextEffect(current:String,available:Set<String>):String?{
        val choices=effects.filter{it in available}
        if(choices.size<2)return null
        return choices[(choices.indexOf(current)+1)%choices.size]
    }
    fun allowed(track:String?,mixing:Boolean,canSetSpeed:Boolean)=!track.isNullOrBlank()&&!mixing&&canSetSpeed
}

@UnstableApi
internal open class SystemMediaControls(context:Context):MediaSession.Callback {
    private val app=context.applicationContext
    companion object{
        const val SPEED="app.remix.player.session.NEXT_SPEED"
        const val EFFECT="app.remix.player.session.NEXT_EFFECT"
        private var attached=java.lang.ref.WeakReference<MediaSession>(null)
        private var lastLayout:String?=null
        private fun speedText(v:Float)=if(v.isFinite())String.format(java.util.Locale.US,"%.2f",v).trimEnd('0').trimEnd('.')+"×" else "—"
        fun buttons(speed:Float=1f,preset:String="Оригинал"):List<CommandButton>{
            val next=SystemMediaPolicy.nextSpeed(speed)
            val nextEffect=SystemMediaPolicy.nextEffect(preset,Presets.all.map{it.name}.toSet())?:"Оригинал"
            val speedIcon=when(next){.8f->R.drawable.session_speed_08;1.25f->R.drawable.session_speed_125;1.5f->R.drawable.session_speed_15;else->R.drawable.session_speed_1}
            val effectIcon=when(nextEffect){
                "Sped Up"->R.drawable.session_fx_up;"Nightcore"->R.drawable.session_fx_nc
                "Slowed + Reverb"->R.drawable.session_fx_sr;"Dreamwave"->R.drawable.session_fx_dw
                "Dark Bass"->R.drawable.session_fx_db;"Club Mix"->R.drawable.session_fx_cl
                "Warm Analog"->R.drawable.session_fx_wa;"Deep Space Motion"->R.drawable.session_fx_ds
                "Phonk Drive"->R.drawable.session_fx_ph;"Sped Up + Reverb"->R.drawable.session_fx_ur
                "Nightcore Reverb"->R.drawable.session_fx_nr;else->R.drawable.session_fx_org
            }
            return listOf(
                CommandButton.Builder().setDisplayName("Скорость "+speedText(speed)+" → "+speedText(next)+" · без эффектов").setIconResId(speedIcon).setSessionCommand(SessionCommand(SPEED,Bundle.EMPTY)).build(),
                CommandButton.Builder().setDisplayName("Ремикс: "+preset+" → "+nextEffect).setIconResId(effectIcon).setSessionCommand(SessionCommand(EFFECT,Bundle.EMPTY)).build()
            )
        }
        fun refreshAttached(){
            val session=attached.get()?:return
            if(android.os.Looper.myLooper()!=session.player.applicationLooper){
                android.os.Handler(session.player.applicationLooper).post{refreshAttached()}
                return
            }
            val speed=session.player.playbackParameters.speed
            val preset=Presets.active.name
            val key="$speed|$preset"
            if(key==lastLayout)return
            runCatching{session.setCustomLayout(buttons(speed,preset))}.onSuccess{lastLayout=key}
        }
    }
    private fun allowedController(c:MediaSession.ControllerInfo)=c.packageName==app.packageName||c.isTrusted
    override fun onConnect(session:MediaSession,controller:MediaSession.ControllerInfo):MediaSession.ConnectionResult{
        val base=super.onConnect(session,controller)
        if(!base.isAccepted||!allowedController(controller))return base
        if(attached.get()!==session){attached=java.lang.ref.WeakReference(session);lastLayout=null}
        val commands=base.availableSessionCommands.buildUpon()
            .add(SessionCommand(SPEED,Bundle.EMPTY)).add(SessionCommand(EFFECT,Bundle.EMPTY)).build()
        return MediaSession.ConnectionResult.AcceptedResultBuilder(session).setAvailableSessionCommands(commands).setAvailablePlayerCommands(base.availablePlayerCommands).build()
    }
    override fun onCustomCommand(session:MediaSession,controller:MediaSession.ControllerInfo,customCommand:SessionCommand,args:Bundle):ListenableFuture<SessionResult>{
        val command=customCommand.customAction
        if(command!=SPEED&&command!=EFFECT)return super.onCustomCommand(session,controller,customCommand,args)
        if(!allowedController(controller))return Futures.immediateFuture(SessionResult(SessionError.ERROR_PERMISSION_DENIED))
        val p=session.player
        if(!SystemMediaPolicy.allowed(p.currentMediaItem?.mediaId,MixerSession.active||p.playerError!=null,p.isCommandAvailable(Player.COMMAND_SET_SPEED_AND_PITCH)))
            return Futures.immediateFuture(SessionResult(SessionError.ERROR_INVALID_STATE))
        val preset=if(command==SPEED){
            val speed=SystemMediaPolicy.nextSpeed(p.playbackParameters.speed)
            if(speed==1f)Presets.all.first()else Preset("Скорость ×"+speed,speed,1f)
        }else{
            val name=SystemMediaPolicy.nextEffect(Presets.active.name,Presets.all.map{it.name}.toSet())
            Presets.all.firstOrNull{it.name==name}
        }?:return Futures.immediateFuture(SessionResult(SessionError.ERROR_NOT_SUPPORTED))
        Presets.active=preset
        p.playbackParameters=PlaybackParameters(preset.speed,preset.pitch)
        refreshAttached()
        PulseWidget.refresh(app)
        return Futures.immediateFuture(SessionResult(SessionResult.RESULT_SUCCESS))
    }
}
''')
draw=root/'app/src/main/res/drawable'
for name,shape in [('speed','M3,17 A9,9 0 1 1 21,17 M12,13 L17,8 M6,17 H18'),('effect','M3,10 V14 M7,7 V17 M11,3 V21 M15,6 V18 M19,9 V15')]:
    (draw/('remix_session_'+name+'.xml')).write_text(f'<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#00000000" android:strokeColor="#FFFFFFFF" android:strokeWidth="2" android:strokeLineCap="round" android:pathData="{shape}"/></vector>')
q=qa.read_text()
anchor='    @Test fun waveformGeometryIsReusedDuringPlayback(){'
assert q.count(anchor)==1
qa.write_text(q.replace(anchor,r'''    @Test fun systemMediaPolicyCyclesAndRejectsUnavailablePlayback(){
        val p=SystemMediaPolicy
        org.junit.Assert.assertEquals(1.25f,p.nextSpeed(1f),0f)
        org.junit.Assert.assertEquals(1.5f,p.nextSpeed(1.25f),0f)
        org.junit.Assert.assertEquals(.8f,p.nextSpeed(1.5f),0f)
        org.junit.Assert.assertEquals(1f,p.nextSpeed(Float.NaN),0f)
        val available=setOf("Оригинал","Sped Up","Sped Up + Reverb","Nightcore","Nightcore Reverb","Slowed + Reverb")
        org.junit.Assert.assertEquals("Sped Up",p.nextEffect("Оригинал",available))
        org.junit.Assert.assertEquals("Оригинал",p.nextEffect("Nightcore Reverb",available))
        val expanded=available+setOf("Dreamwave","Dark Bass","Club Mix","Warm Analog","Deep Space Motion","Phonk Drive")
        var current="Оригинал"
        val visited=mutableSetOf(current)
        repeat(expanded.size-1){current=p.nextEffect(current,expanded)!!;org.junit.Assert.assertTrue(visited.add(current))}
        org.junit.Assert.assertEquals(expanded,visited)
        org.junit.Assert.assertEquals("Оригинал",p.nextEffect(current,expanded))
        org.junit.Assert.assertNull(p.nextEffect("Оригинал",setOf("Оригинал")))
        for(track in listOf(null,"","track"))for(mixing in listOf(false,true))for(speed in listOf(false,true))
            org.junit.Assert.assertEquals(track=="track"&&!mixing&&speed,p.allowed(track,mixing,speed))
    }
'''+anchor))
print('PASS: system media callback and two custom actions wired to the existing session')

# QA51 device feedback: a single navigation menu; explicit subpage back.
edit('MainActivity.kt','header.addView(iconButton(R.drawable.remix_settings,"Настройки"){screen="Настройки";render()});','')
edit('MainActivity.kt','else if(screen!="Музыка"){screen="Музыка";render()}else{isEnabled=false;','else if(screen=="Настройки"&&settingsPage!=null){settingsPage=null;render()}else if(screen!="Музыка"){screen="Музыка";render()}else{isEnabled=false;')
# Make normal mini-player seekable and identify the current song on lyrics screen too.
edit('MainActivity.kt','compactTransport.visibility=if(full)View.GONE else View.VISIBLE','compactTransport.visibility=if(player)View.GONE else View.VISIBLE')
edit('MainActivity.kt','seek.visibility=if(full)View.VISIBLE else View.GONE','seek.visibility=if(player)View.VISIBLE else View.GONE;miniTimeline.visibility=if(player)View.GONE else View.VISIBLE')
edit('MainActivity.kt','timeRow.visibility=if(full)View.VISIBLE else View.GONE','timeRow.visibility=if(player)View.VISIBLE else View.GONE')
edit('MainActivity.kt','transportControls.visibility=if(full)View.VISIBLE else View.GONE','transportControls.visibility=if(player)View.VISIBLE else View.GONE')
edit('MainActivity.kt','compactTransport.addView(compactPlay);compactTransport.addView(iconButton','compactTransport.addView(iconButton(R.drawable.remix_previous,"Предыдущая композиция"){stopPreview();controller?.seekToPrevious()});compactTransport.addView(compactPlay);compactTransport.addView(iconButton')
print("PASS: device feedback navigation and mini transport")

# Native in-app compact seek bar and bounded mini cover lookup using the existing artwork cache.
shutil.copyfile(Path(__file__).parent/'MiniArtworkGate.kt',src/'MiniArtworkGate.kt')
edit('MainActivity.kt','    private lateinit var compactTransport:LinearLayout',r'''    private lateinit var miniCover:ImageView
    private lateinit var miniArtist:TextView
    private lateinit var miniInfo:LinearLayout
    private var miniSpokenTitle:String?=null
    private var miniSpokenArtist:String?=null
    private lateinit var miniSeek:SeekBar
    private lateinit var miniTimeline:LinearLayout
    private lateinit var miniElapsed:TextView
    private lateinit var miniDuration:TextView
    private val miniArtworkGate=MiniArtworkGate()
    private fun syncMiniArtwork(key:String?){
        if(!::miniCover.isInitialized)return
        if(miniArtworkGate.select(key)){miniCover.scaleType=ImageView.ScaleType.CENTER_INSIDE;miniCover.setImageResource(R.drawable.remix_artwork)}
        if(key==null||miniArtworkGate.resolved)return
        coverCache.get(key)?.let{miniCover.scaleType=ImageView.ScaleType.CENTER_CROP;miniCover.setImageBitmap(it);miniArtworkGate.resolve(key);return}
        if(missingCovers.get(key)!=null){miniArtworkGate.resolve(key);return}
        if(!uiStarted||isDestroyed||!miniArtworkGate.start(key))return
        try{
            coverIo.execute{
                val bitmap=runCatching{val r=MediaMetadataRetriever();try{
                    r.setDataSource(applicationContext,Uri.parse(key))
                    val bytes=r.embeddedPicture?:return@runCatching null
                    if(bytes.size>12*1024*1024)return@runCatching null
                    val bounds=android.graphics.BitmapFactory.Options().apply{inJustDecodeBounds=true}
                    android.graphics.BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
                    val sample=PlayerUiSafety.coverSample(bounds.outWidth,bounds.outHeight)?:return@runCatching null
                    android.graphics.BitmapFactory.decodeByteArray(bytes,0,bytes.size,android.graphics.BitmapFactory.Options().apply{inSampleSize=sample})
                }finally{runCatching{r.release()}}}.getOrNull()
                runOnUiThread{
                    if(!isDestroyed&&miniArtworkGate.finish(key)){
                        if(bitmap==null)missingCovers.put(key,true)else coverCache.put(key,bitmap)
                        if(uiStarted&&screen!="Плеер"){
                            val currentTrack=libraryIndex.get(MixerSession.request?.source)?:current()
                            syncMiniArtwork(currentTrack?.let{libraryIndex.get(it.group)?:it}?.uri)
                        }
                    }
                }
            }
        }catch(e:java.util.concurrent.RejectedExecutionException){miniArtworkGate.finish(key)}
    }
    private lateinit var compactTransport:LinearLayout''')
edit('MainActivity.kt','compactTransport.addView(now,weight());bar.addView(compactTransport);now.minimumHeight=dp(48);',r'''miniCover=ImageView(this).apply{setImageResource(R.drawable.remix_artwork);scaleType=ImageView.ScaleType.CENTER_INSIDE;contentDescription="Обложка текущей песни";background=rounded(surface,8);clipToOutline=true;setOnClickListener{miniInfo.performClick()}}
        compactTransport.addView(miniCover,LinearLayout.LayoutParams(dp(44),dp(44)).apply{marginEnd=dp(8)})
        miniInfo=column();miniInfo.minimumHeight=dp(48);miniInfo.gravity=Gravity.CENTER_VERTICAL;now.minimumHeight=0;now.textSize=14f
        miniArtist=label("",11,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END;importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO}
        miniInfo.addView(now);miniInfo.addView(miniArtist);compactTransport.addView(miniInfo,weight());bar.addView(compactTransport);
        miniSeek=SeekBar(this).apply{
            max=1000;contentDescription="Перемотка мини-плеера"
            progressTintList=android.content.res.ColorStateList.valueOf(accent)
            thumb=GradientDrawable().apply{shape=GradientDrawable.OVAL;setColor(accent);setSize(dp(10),dp(10))}
            thumbOffset=dp(5);splitTrack=false;setPadding(dp(6),0,dp(6),0)
            setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener{
                override fun onStartTrackingTouch(s:SeekBar){dragging=true;seekTarget=currentSeekTarget()}
                override fun onStopTrackingTouch(s:SeekBar){val target=seekTarget;seekTarget=null;dragging=false;applySeek(target,s.progress)}
                override fun onProgressChanged(s:SeekBar,p:Int,user:Boolean){if(user&&!dragging)applySeek(currentSeekTarget(),p)}
            })
        };bar.addView(miniSeek,LinearLayout.LayoutParams(-1,dp(32)))''')
edit('MainActivity.kt','        val mode=if(full)1 else 0','        val mode=if(player)1 else 0')
edit('MainActivity.kt','        compactPlay.contentDescription=if(play.text.toString()=="▶")"Воспроизвести" else "Пауза"',r'''        val playDescription=if(android.text.TextUtils.equals(play.text,"▶"))"Воспроизвести" else "Пауза"
        if(!android.text.TextUtils.equals(compactPlay.contentDescription,playDescription))compactPlay.contentDescription=playDescription
        if(!player){
            val t=libraryIndex.get(MixerSession.request?.source)?:current()
            val meta=t?.let{LyricsMatch.query(it.title,it.artist)}
            val title=meta?.title?.ifBlank{t?.title.orEmpty()}?:"Выберите композицию"
            val artist=meta?.artist.orEmpty()
            val media=controller
            val duration=media?.duration?.coerceAtLeast(0L)?:0L
            val position=(media?.currentPosition?:0L).coerceIn(0L,duration)
            if(::miniElapsed.isInitialized){setTextChanged(miniElapsed,fmt(position));setTextChanged(miniDuration,if(duration>0)fmt(duration)else "—")}
            setTextChanged(now,title)
            setTextChanged(miniArtist,artist)
            if(miniArtist.visibility!=(if(artist.isBlank())View.GONE else View.VISIBLE))miniArtist.visibility=if(artist.isBlank())View.GONE else View.VISIBLE
            val spoken="Открыть экран воспроизведения: "+title+(if(artist.isBlank())"" else " · "+artist)
            if(!android.text.TextUtils.equals(miniInfo.contentDescription,spoken)){
                miniSpokenTitle=title;miniSpokenArtist=artist
                miniInfo.contentDescription=spoken
            }
            val seekEnabled=controller?.duration?.let{it>0}==true&&!MixerSession.active
            if(miniSeek.isEnabled!=seekEnabled)miniSeek.isEnabled=seekEnabled
            if(!dragging){
                val p=controller;val dur=p?.duration?:0L
                val progress=if(dur>0)(1000.0*(p?.currentPosition?:0L)/dur).toInt().coerceIn(0,1000) else 0
                if(miniSeek.progress!=progress)miniSeek.progress=progress
            }
            val source=t?.let{libraryIndex.get(it.group)?:it}
            syncMiniArtwork(source?.uri)
        }''')
print("PASS: compact metadata, real seek bar and artwork")

# QA51: no 2000-track retention limit in local history. Migrate legacy JSON once,
# update a single indexed row per checkpoint; keep archive parsing limits separate.
(src/'StatsStore.kt').write_text(r'''
package app.remix.player

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import org.json.JSONArray

internal class ListeningHistoryDb(context:Context,name:String,private val migrate:Boolean=false):
    SQLiteOpenHelper(context.applicationContext,name,null,1) {
    private val app=context.applicationContext
    override fun onCreate(db:SQLiteDatabase){
        db.execSQL("CREATE TABLE listening (id TEXT PRIMARY KEY NOT NULL, played INTEGER NOT NULL, last INTEGER NOT NULL)")
        db.execSQL("CREATE INDEX listening_last ON listening(last DESC)")
        if(migrate){
            val raw=app.getSharedPreferences("listening_stats",Context.MODE_PRIVATE).getString("entries","[]")
            val entries=runCatching{val a=JSONArray(raw);ListeningStats.recover(a.length()){val o=a.getJSONObject(it);ListeningStats.Entry(o.getString("id"),o.getLong("ms"),o.getLong("last"))}}.getOrDefault(emptyList())
            for(e in entries)merge(db,e)
        }
    }
    override fun onUpgrade(db:SQLiteDatabase,oldVersion:Int,newVersion:Int){error("Unsupported history database version")}
    private fun valid(e:ListeningStats.Entry)=e.id.isNotBlank()&&e.id.length<=8192&&e.playedMs>0&&e.lastMs>=0
    private fun values(id:String,played:Long,last:Long)=ContentValues().apply{put("id",id);put("played",played);put("last",last)}
    private fun merge(db:SQLiteDatabase,e:ListeningStats.Entry){
        if(!valid(e))return
        db.insertWithOnConflict("listening",null,values(e.id,e.playedMs,e.lastMs),SQLiteDatabase.CONFLICT_IGNORE)
        db.execSQL("UPDATE listening SET played=max(played,?),last=max(last,?) WHERE id=?",arrayOf<Any>(e.playedMs,e.lastMs,e.id))
    }
    fun record(id:String,elapsed:Long,now:Long){
        if(!valid(ListeningStats.Entry(id,elapsed,now))||elapsed>15000L)return
        val db=writableDatabase
        db.beginTransaction()
        try{
            db.insertWithOnConflict("listening",null,values(id,0,now),SQLiteDatabase.CONFLICT_IGNORE)
            db.execSQL("UPDATE listening SET played=CASE WHEN played>? THEN ? ELSE played+? END,last=max(last,?) WHERE id=?",
                arrayOf<Any>(Long.MAX_VALUE-elapsed,Long.MAX_VALUE,elapsed,now,id))
            db.setTransactionSuccessful()
        }finally{db.endTransaction()}
    }
    fun importRows(entries:List<ListeningStats.Entry>){
        val db=writableDatabase;db.beginTransaction()
        try{entries.forEach{merge(db,it)};db.setTransactionSuccessful()}finally{db.endTransaction()}
    }
    fun read():List<ListeningStats.Entry>{
        val entries=ArrayList<ListeningStats.Entry>()
        readableDatabase.query("listening",arrayOf("id","played","last"),null,null,null,null,"last DESC,id ASC").use{c->
            while(c.moveToNext())entries.add(ListeningStats.Entry(c.getString(0),c.getLong(1),c.getLong(2)))
        }
        return entries
    }
}

object StatsStore {
    @Volatile var revision=0L;private set
    @Volatile private var instance:ListeningHistoryDb?=null
    @Synchronized private fun store(context:Context)=instance?:ListeningHistoryDb(context,"remix-listening.db",true).also{instance=it}
    // Bounded work per listening checkpoint; no full history serialization.
    fun record(context:Context,id:String,elapsed:Long,now:Long){
        runCatching{store(context).record(id,elapsed,now)}.onFailure{android.util.Log.w("RemixHistory","History write failed",it)}
    }
    @Synchronized fun importHistory(context:Context,incoming:List<ListeningStats.Entry>){
        store(context).importRows(incoming);revision++
    }
    fun read(context:Context):List<ListeningStats.Entry> = runCatching{store(context).read()}.onFailure{android.util.Log.w("RemixHistory","History read failed",it)}.getOrDefault(emptyList())
    // Compatibility with existing callers: merge instead of deleting unseen rows.
    fun save(context:Context,entries:List<ListeningStats.Entry>){importHistory(context,entries)}
}
''')
edit('PlaybackService.kt','if(lastPlaying&&lastId!=null&&delta in 1..15000){history=ListeningStats.add(history,lastId!!,delta,System.currentTimeMillis());StatsStore.save(this,history)}','if(lastPlaying&&lastId!=null&&delta in 1..15000){StatsStore.record(this,lastId!!,delta,System.currentTimeMillis())}')
edit('MainActivity.kt','История ограничена последними 2000 версиями.','История хранится локально без автоматического удаления.')
edit('MainActivity.kt','    private fun historyScreen(){','    private var historyPage=50\n    private fun historyScreen(){')
edit('MainActivity.kt','entries.take(50).forEach(::addEntry)','entries.take(historyPage).forEach(::addEntry);if(entries.size>historyPage)body.addView(btn("Показать ещё 50"){historyPage=(historyPage+50).coerceAtMost(entries.size);render()})')
print("PASS: persistent indexed listening statistics and paging")

# QA51: unified online discovery page. Existing Commons/Jamendo and direct HTTPS
# remain available as fallback sources, without forcing credentials for Audius.
shutil.copyfile(Path(__file__).parent/'AudiusCatalog.kt',src/'AudiusCatalog.kt')
p=src/'MainActivity.kt';s=p.read_text()
old='private fun downloads(){heading("Загрузки");'
assert s.count(old)==1
s=s.replace(old,r'''private var onlineRows=listOf<AudiusCatalog.Song>()
    private var onlineQuery=""
    private var onlineStatus=""
    private var onlineBusy=false
    private fun onlineLookup(kind:String,term:String=""){
        if(onlineBusy||stemBusy)return
        onlineBusy=true;onlineStatus="Поиск…";onlineRows=emptyList();render()
        io.execute{
            val result=runCatching{when(kind){"popular"->AudiusCatalog.trending();"latest"->AudiusCatalog.latest();else->AudiusCatalog.search(term)}}
            runOnUiThread{if(!isDestroyed){
                onlineBusy=false
                result.onSuccess{rows->onlineRows=rows;onlineStatus=if(rows.isEmpty())"Ничего не найдено. Попробуйте другое название или источник." else "Найдено: "+rows.size}
                    .onFailure{onlineStatus="Каталог недоступен: "+(it.message?:"ошибка сети")}
                if(screen=="Загрузки")render()
            }}
        }
    }
    private fun downloadOnlineSong(song:AudiusCatalog.Song){
        if(stemBusy)return
        if(!song.downloadable){toast("Автор не разрешил скачивание");return}
        val link=AudiusCatalog.downloadUrl(song)
        stemWork("Скачивание "+song.title+"…",{MusicDownload.fetch(this,link){n->updateWork("Скачивание: "+n+"%")}},discard={file->file.delete()}){file->
            val uri=androidx.core.content.FileProvider.getUriForFile(this,"app.remix.player.files",file).toString()
            val t=Track(uri,song.title,song.artist,uri)
            tracks.add(t);save();screen="Музыка";start(t);toast("Песня скачана; доступна офлайн")
        }
    }
    private fun downloads(){
        heading("Онлайн")
        val field=EditText(this).apply{hint="Песня или исполнитель";setSingleLine();setText(onlineQuery)}
        body.addView(field)
        body.addView(btn(if(onlineBusy)"Поиск…" else "Найти музыку"){
            val q=field.text.toString().trim();if(q.isBlank()||q.length>200)toast("Введите название песни или исполнителя")else{onlineQuery=q;onlineLookup("search",q)}
        })
        val explore=row()
        explore.addView(btn("Популярное"){onlineLookup("popular")},weight())
        explore.addView(btn("Новинки"){onlineLookup("latest")},weight())
        body.addView(explore)
        val prefs=getSharedPreferences("online_discovery",MODE_PRIVATE)
        val personalize=prefs.getBoolean("recommendations",false)
        body.addView(btn(if(personalize)"Рекомендации по моим прослушиваниям · вкл." else "Рекомендации по моим прослушиваниям · выкл."){
            if(personalize){prefs.edit().putBoolean("recommendations",false).apply();render()}
            else sheet("Персональные рекомендации","История остаётся на устройстве. При запросе рекомендаций каталогу отправляется имя часто прослушиваемого исполнителя; аудио и полный журнал не отправляются.",listOf("Разрешить" to {prefs.edit().putBoolean("recommendations",true).apply();render()}))
        })
        if(personalize)body.addView(btn("Подобрать музыку"){
            val artist=StatsStore.read(this).sortedByDescending{it.playedMs}.asSequence().mapNotNull{libraryIndex.get(it.id)?.artist}.firstOrNull{it.isNotBlank()&&it!="Неизвестный исполнитель"}
            if(artist==null)toast("Пока недостаточно истории")else{onlineQuery=artist.take(200);onlineLookup("search",onlineQuery)}
        })
        if(onlineStatus.isNotBlank())body.addView(label(onlineStatus,13,muted))
        for(song in onlineRows){
            body.addView(label(song.title,16,Color.WHITE,true))
            body.addView(label(listOf(song.artist,song.genre,fmt(song.seconds*1000)).filter{it.isNotBlank()}.joinToString(" · "),12,muted))
            if(song.downloadable)body.addView(btn("Скачать и слушать"){downloadOnlineSong(song)})
            else body.addView(label("Скачивание не разрешено автором",12,muted))
        }
        body.addView(label("Каталог Audius · наличие конкретной песни зависит от каталога и разрешения автора.",12,muted))
        body.addView(btn("Другие источники и ссылка…"){sheet("Другие источники",actions=listOf("Свободные записи Commons" to {commonsDialog()},"Jamendo" to {catalogDialog()},"Скачать по HTTPS-ссылке" to {onlineDirectDialog()}))})
        if(stemBusy)body.addView(label(stemStatus,14,accent))
    }
    private fun onlineDirectDialog(){
        val field=EditText(this).apply{hint="https://…/song.mp3";setSingleLine()}
        android.app.AlertDialog.Builder(this).setTitle("Разрешённая ссылка на аудиофайл").setMessage("Скачивайте только файлы, для которых правообладатель разрешил загрузку.").setView(field).setNegativeButton("Отмена",null).setPositiveButton("Скачать"){_,_->
            val link=field.text.toString().trim()
            if(link.isBlank())toast("Введите ссылку")else stemWork("Загрузка…",{MusicDownload.fetch(this,link){n->updateWork("Скачивание: "+n+"%")}},discard={file->file.delete()}){file->
                val uri=androidx.core.content.FileProvider.getUriForFile(this,"app.remix.player.files",file).toString()
                val r=MediaMetadataRetriever();var title="Аудио";var artist="Неизвестный исполнитель"
                try{r.setDataSource(file.absolutePath);title=r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_TITLE)?:title;artist=r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ARTIST)?:artist}catch(_:Exception){}finally{runCatching{r.release()}}
                tracks.add(Track(uri,title,artist,uri));save();screen="Музыка";render()
            }
        }.show()
    }
    private fun legacyDownloads(){heading("Загрузки");''')
# Keep internal route stable so existing navigation and tests retain their IDs.
s=s.replace('val button=btn(name){closeDrawer();screen=name;render()}','val button=btn(if(name=="Загрузки")"Онлайн" else name){closeDrawer();screen=name;render()}')
p.write_text(s)
print("PASS: online catalog and opt-in local listening based discovery")

# Do not load all history into the playback service at launch or every import.
edit('PlaybackService.kt','private var historyRevision=StatsStore.revision;private var history=listOf<ListeningStats.Entry>();','')
edit('PlaybackService.kt','if(historyRevision!=StatsStore.revision){history=StatsStore.read(this);historyRevision=StatsStore.revision}','')
edit('PlaybackService.kt','history=StatsStore.read(this);','')
