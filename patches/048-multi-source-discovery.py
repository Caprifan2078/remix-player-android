#!/usr/bin/env python3
"""Multi-catalog discovery with source-specific results and honest access labels."""
from pathlib import Path
import sys, shutil
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';p=src/'MainActivity.kt'
s=p.read_text()
def section(a,b,new):
    global s
    start=s.index(a);end=s.index(b,start)
    s=s[:start]+new+s[end:]

section('    private var onlineRows=listOf<AudiusCatalog.Song>()','    private fun downloadOnlineSong(',r'''    private var onlineRows=listOf<AudiusCatalog.Song>()
    private var onlineRecordings=listOf<RecordingCatalog.Song>()
    private var onlineStore=listOf<StoreCatalog.Song>()
    private var onlineJamendo=listOf<JamendoCatalog.Song>()
    private var onlineCommons=listOf<FreeAudioCatalog.Song>()
    private var playableOnly=false
    private var onlineQuery=""
    private var onlineSubmitted=""
    private var onlineMode="idle"
    private var onlineBusy=false
    private var downloadableOnly=false
    private var onlineGeneration=0L
    private var onlineExecutor:java.util.concurrent.ThreadPoolExecutor?=null
    private val onlineTasks=ArrayList<java.util.concurrent.Future<*>>()
    private fun cancelOnlineTasks(){
        onlineTasks.forEach{it.cancel(true)}
        onlineTasks.clear();onlineExecutor?.purge()
    }
    private var onlineResults:LinearLayout?=null
    private val onlineSources=linkedMapOf<String,String>()
    private fun jamendoClient()=getSharedPreferences("catalog",MODE_PRIVATE).getString("client","").orEmpty()
    private fun configureJamendo(){
        val field=EditText(this).apply{hint="Jamendo Client ID";setSingleLine();setText(jamendoClient());filters=arrayOf(android.text.InputFilter.LengthFilter(128))}
        val dialog=android.app.Dialog(this)
        val panel=lyricSearchPanel()
        panel.addView(label("Подключить Jamendo",20,Color.WHITE,true))
        panel.addView(label("Официальный каталог независимой музыки. Нужен Client ID для доступа к API.",13,muted));panel.addView(field)
        panel.addView(btn("Получить Client ID"){openSearchPage("https://devportal.jamendo.com/")})
        panel.addView(btn("Подключить"){
            val client=field.text.toString().trim()
            if(!JamendoCatalog.validClient(client)){field.error="Некорректный Client ID";return@btn}
            getSharedPreferences("catalog",MODE_PRIVATE).edit().putString("client",client).apply()
            dialog.dismiss()
            if(onlineMode!="idle")onlineLookup(onlineMode,onlineSubmitted)else render()
        })
        panel.addView(btn("Отмена"){dialog.dismiss()});showLyricPanel(dialog,panel)
    }
    private fun onlineCountry()=getSharedPreferences("online_discovery",MODE_PRIVATE).getString("country","US")?.takeIf{it in StoreCatalog.countries}?:"US"
    private fun chooseOnlineCountry(){
        val choices=StoreCatalog.countries
        val names=listOf("США","Польша","Великобритания","Германия","Россия")
        android.app.AlertDialog.Builder(this).setTitle("Регион Apple Music / iTunes").setSingleChoiceItems(names.toTypedArray(),choices.indexOf(onlineCountry())){d,i->
            d.dismiss()
            getSharedPreferences("online_discovery",MODE_PRIVATE).edit().putString("country",choices[i]).apply()
            render()
            if(onlineMode=="popular"||onlineMode=="search")onlineLookup(onlineMode,onlineSubmitted)
        }.setNegativeButton("Отмена",null).show()
    }
    private fun onlineLookup(kind:String,term:String=""){
        if(stemBusy)return
        if(kind=="search"&&(term.isBlank()||term.length>200)){toast("Введите название или исполнителя");return}
        cancelOnlineTasks()
        val generation=++onlineGeneration
        onlineMode=kind;onlineSubmitted=term;onlineBusy=true
        onlineRows=emptyList();onlineRecordings=emptyList();onlineStore=emptyList();onlineJamendo=emptyList();onlineCommons=emptyList();onlineSources.clear()
        val country=onlineCountry()
        val jamendo=jamendoClient().takeIf{JamendoCatalog.validClient(it)}
        val tasks=when(kind){"search"->listOf("MusicBrainz","iTunes","Audius","Commons");"popular"->listOf("Apple Music · "+country,"Audius");else->listOf("Audius")}+(if(jamendo!=null)listOf("Jamendo")else emptyList())
        for(name in tasks)onlineSources[name]="Поиск…"
        if(jamendo==null)onlineSources["Jamendo"]="Не подключён"
        var pending=tasks.size
        renderOnlineResults()
        val pool=onlineExecutor?:java.util.concurrent.ThreadPoolExecutor(5,5,15L,java.util.concurrent.TimeUnit.SECONDS,java.util.concurrent.ArrayBlockingQueue<Runnable>(5)).apply{allowCoreThreadTimeOut(true);onlineExecutor=this}
        fun <T> submit(name:String,load:()->List<T>,apply:(List<T>)->Unit){
            onlineTasks.add(pool.submit{
                val result=runCatching{load()}
                runOnUiThread{
                    if(!isDestroyed&&generation==onlineGeneration){
                        result.onSuccess{rows->apply(rows);onlineSources[name]=if(rows.isEmpty())"Нет совпадений" else rows.size.toString()}
                            .onFailure{onlineSources[name]="Недоступен"}
                        pending--;onlineBusy=pending>0
                        if(!onlineBusy)onlineTasks.clear()
                        if(screen=="Загрузки")renderOnlineResults()
                    }
                }
            })
        }
        if(kind=="search"){
            submit("MusicBrainz",{RecordingCatalog.search(term)}){onlineRecordings=it}
            submit("iTunes",{StoreCatalog.search(term,country)}){onlineStore=it}
            submit("Commons",{FreeAudioCatalog.search(term)}){onlineCommons=it}
        }else if(kind=="popular")submit("Apple Music · "+country,{StoreCatalog.chart(country)}){onlineStore=it}
        if(jamendo!=null)submit("Jamendo",{JamendoCatalog.discover(jamendo,kind,term)}){onlineJamendo=it}
        submit("Audius",{when(kind){"popular"->AudiusCatalog.trending();"latest"->AudiusCatalog.latest();"underground"->AudiusCatalog.underground();else->AudiusCatalog.search(term)}}){onlineRows=it}
    }
    private fun cancelOnlineLookup(){
        onlineGeneration++;cancelOnlineTasks();onlineBusy=false
        onlineSources.entries.forEach{if(it.value=="Поиск…")it.setValue("Остановлен")}
        renderOnlineResults()
    }
    private fun onlineDetails(entry:DiscoveryRank.Entry){
        val mb=onlineRecordings.firstOrNull{entry.source=="MusicBrainz"&&it.id==entry.id}
        val apple=onlineStore.firstOrNull{entry.source=="Apple"&&it.id==entry.id}
        val audius=onlineRows.firstOrNull{entry.source=="Audius"&&it.id==entry.id}
        val jamendo=onlineJamendo.firstOrNull{entry.source=="Jamendo"&&it.id==entry.id}
        val commons=onlineCommons.firstOrNull{entry.source=="Commons"&&it.id==entry.id}
        val actions=mutableListOf<Pair<String,()->Unit>>()
        onlineListenUrl(entry)?.let{url->actions.add("Предпрослушивание" to {showOnlineSample(entry,url)})}
        if(jamendo?.download!=null)actions.add("Скачать и слушать офлайн" to {downloadJamendoSong(jamendo)})
        if(commons!=null){actions.add("Скачать · "+commons.license to {downloadCommonsSong(commons)});actions.add("Автор и лицензия записи" to {openSearchPage(commons.page)})}
        if(jamendo!=null)actions.add("Открыть Jamendo" to {openSearchPage("https://www.jamendo.com/track/"+jamendo.id)})
        if(audius?.downloadable==true)actions.add("Скачать и слушать офлайн" to {downloadOnlineSong(audius)})
        if(audius!=null){
            AudiusCatalog.pageUrl(audius)?.let{url->actions.add((if(audius.streamable)"Слушать на Audius" else "Открыть страницу Audius") to {openSearchPage(url)})}
        }
        if(apple!=null)actions.add("Открыть Apple Music / iTunes" to {openSearchPage(apple.url)})
        if(mb!=null)actions.add("Сведения о записи MusicBrainz" to {openSearchPage("https://musicbrainz.org/recording/"+mb.id)})
        val title=listOf(entry.title,entry.edition,entry.date.take(4)).filter{it.isNotBlank()}.distinct().joinToString(" ")
        actions.add("Найти эту версию в интернете" to {webSongSearch(title,entry.artist,false)})
        actions.add("Найти текст песни" to {webSongSearch(entry.title,entry.artist,true)})
        actions.add("Другие источники" to {onlineSourcesSheet()})
        sheet(entry.title,listOf(entry.artist,DiscoveryRank.label(entry),if(entry.ms>0)fmt(entry.ms) else "",if(entry.downloadable)"Источник разрешает загрузку" else "Загрузка в приложении не предоставляется этим источником").filter{it.isNotBlank()}.joinToString("\n"),actions)
    }
    private fun onlineSourcesSheet(){
        sheet("Другие источники", "Можно импортировать аудиофайл, приобретённый или полученный с разрешения автора.",listOf(
            "Свободные записи Commons" to {commonsDialog()},
            "Подключить Jamendo" to {configureJamendo()},
            "Jamendo · отдельный поиск" to {catalogDialog()},
            "Скачать по разрешённой HTTPS-ссылке" to {onlineDirectDialog()},
            "Импортировать аудиофайл" to {addingTo=null;picker.launch(arrayOf("audio/*"))}
        ))
    }
    private fun onlineListenUrl(entry:DiscoveryRank.Entry):String?=when(entry.source){
        "Audius"->onlineRows.firstOrNull{it.id==entry.id}?.let{AudiusCatalog.streamUrl(it)}
        "Jamendo"->onlineJamendo.firstOrNull{it.id==entry.id}?.audio
        "Commons"->onlineCommons.firstOrNull{it.id==entry.id}?.audio
        else->null
    }
    private var onlineSample:androidx.media3.exoplayer.ExoPlayer?=null
    private var onlineSampleDialog:android.app.Dialog?=null
    private var onlineSampleTimeout:Runnable?=null
    private fun releaseOnlineSample(){
        onlineSampleTimeout?.let{handler.removeCallbacks(it)};onlineSampleTimeout=null
        val old=onlineSample;onlineSample=null
        old?.release()
    }
    private fun closeOnlineSample(){
        val dialog=onlineSampleDialog;onlineSampleDialog=null
        releaseOnlineSample()
        if(dialog?.isShowing==true)dialog.dismiss()
    }
    private fun showOnlineSample(entry:DiscoveryRank.Entry,url:String){
        if(stemBusy||MixerSession.active){toast("Завершите обработку или микшер");return}
        if(onlineListenUrl(entry)!=url||CatalogMediaPolicy.validHttps(url)==null){toast("Источник не разрешает прослушивание");return}
        closeOnlineSample()
        controller?.pause()
        val dialog=android.app.Dialog(this)
        val panel=lyricSearchPanel()
        panel.addView(label(entry.title,22,Color.WHITE,true));panel.addView(label(entry.artist,15,muted))
        panel.addView(label(DiscoveryRank.label(entry).ifBlank{"Год и версия не указаны"},13,muted))
        val status=label("Загрузка аудио…",14,accent);panel.addView(status)
        val control=btn("Пауза"){}
        panel.addView(control)
        val seek=SeekBar(this).apply{max=1000;isEnabled=false};panel.addView(seek)
        panel.addView(label("Поток источника · без сохранения файла · до 45 секунд воспроизведения",12,muted))
        if(entry.downloadable)panel.addView(btn("Скачать эту запись"){
            closeOnlineSample()
            when(entry.source){
                "Audius"->onlineRows.firstOrNull{it.id==entry.id&&it.downloadable}?.let{downloadOnlineSong(it)}
                "Jamendo"->onlineJamendo.firstOrNull{it.id==entry.id&&it.download!=null}?.let{downloadJamendoSong(it)}
                "Commons"->onlineCommons.firstOrNull{it.id==entry.id}?.let{downloadCommonsSong(it)}
            }
        }.apply{background=rounded(accent,12);setTextColor(bg)})
        panel.addView(btn("Закрыть"){closeOnlineSample()})
        dialog.setOnDismissListener{if(onlineSampleDialog===dialog){onlineSampleDialog=null;releaseOnlineSample()}}
        onlineSampleDialog=dialog;showLyricPanel(dialog,panel)
        try{
            val p=androidx.media3.exoplayer.ExoPlayer.Builder(this).build()
            onlineSample=p
            p.setAudioAttributes(androidx.media3.common.AudioAttributes.Builder().setUsage(androidx.media3.common.C.USAGE_MEDIA).setContentType(androidx.media3.common.C.AUDIO_CONTENT_TYPE_MUSIC).build(),true)
            p.setHandleAudioBecomingNoisy(true)
            var remaining=45000L
            var startedAt=0L
            fun end(){
                if(onlineSample!==p)return
                releaseOnlineSample();status.text="Предпрослушивание завершено";control.isEnabled=false;seek.isEnabled=false
            }
            val timer=object:Runnable{
                override fun run(){
                    if(onlineSample!==p||!dialog.isShowing)return
                    val elapsed=if(p.isPlaying&&startedAt>0)android.os.SystemClock.elapsedRealtime()-startedAt else 0
                    if(remaining-elapsed<=0){end();return}
                    val duration=p.duration
                    if(duration>0){seek.isEnabled=p.isCurrentMediaItemSeekable;seek.progress=((p.currentPosition.coerceIn(0,duration)*1000)/duration).toInt()}
                    handler.postDelayed(this,250)
                }
            }
            onlineSampleTimeout=timer
            p.addListener(object:androidx.media3.common.Player.Listener{
                override fun onIsPlayingChanged(isPlaying:Boolean){
                    if(onlineSample!==p)return
                    val now=android.os.SystemClock.elapsedRealtime()
                    if(isPlaying){startedAt=now;control.text="Пауза";status.text="Воспроизведение"}
                    else{if(startedAt>0)remaining=(remaining-(now-startedAt)).coerceAtLeast(0);startedAt=0;control.text="Продолжить";if(p.playbackState==androidx.media3.common.Player.STATE_READY)status.text="Пауза"}
                }
                override fun onPlaybackStateChanged(state:Int){
                    if(onlineSample!==p)return
                    if(state==androidx.media3.common.Player.STATE_ENDED)end()
                    else if(state==androidx.media3.common.Player.STATE_BUFFERING)status.text="Буферизация…"
                }
                override fun onPlayerError(error:androidx.media3.common.PlaybackException){
                    if(onlineSample!==p)return
                    releaseOnlineSample();status.text="Источник не открыл поток. Попробуйте другую запись.";control.isEnabled=false;seek.isEnabled=false
                }
            })
            control.setOnClickListener{if(onlineSample===p){if(p.playWhenReady)p.pause()else p.play()}}
            seek.setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener{
                override fun onStartTrackingTouch(bar:SeekBar){}
                override fun onProgressChanged(bar:SeekBar,progress:Int,fromUser:Boolean){}
                override fun onStopTrackingTouch(bar:SeekBar){if(onlineSample===p&&p.duration>0&&p.isCurrentMediaItemSeekable)p.seekTo(p.duration*bar.progress/1000)}
            })
            p.setMediaItem(androidx.media3.common.MediaItem.fromUri(url));p.prepare();p.play()
            handler.post(timer)
        }catch(e:Exception){releaseOnlineSample();status.text="Не удалось начать прослушивание";control.isEnabled=false}
    }
    private fun addDownloadedOnline(file:java.io.File,title:String,artist:String,album:String=""){
        val uri=androidx.core.content.FileProvider.getUriForFile(this,"app.remix.player.files",file).toString()
        val t=Track(uri,title,artist,uri,album=album)
        tracks.add(t)
        if(!saveLibrary(true)){tracks.remove(t);reindex();file.delete();toast("Не удалось сохранить песню");return}
        screen="Музыка";start(t);toast("Песня скачана; доступна офлайн")
    }
    private fun downloadJamendoSong(song:JamendoCatalog.Song){
        if(stemBusy||song.download==null)return
        val key=jamendoClient()
        if(!JamendoCatalog.validClient(key)){configureJamendo();return}
        closeOnlineSample()
        stemWork("Проверка разрешения и загрузка…",{
            val live=JamendoCatalog.discover(key,"download",song.id).singleOrNull{it.id==song.id}
            val url=live?.download?:error("Источник больше не разрешает скачивание")
            MusicDownload.fetch(this,url,"Jamendo"){n->updateWork("Скачивание: "+n+"%")}
        },discard={file->file.delete()}){file->addDownloadedOnline(file,song.title,song.artist,song.album)}
    }
    private fun downloadCommonsSong(song:FreeAudioCatalog.Song){
        if(stemBusy)return
        closeOnlineSample()
        android.app.AlertDialog.Builder(this).setTitle(song.title).setMessage("Автор: "+song.artist+"\nЛицензия: "+song.license+"\nСведения об авторстве: "+song.page).setNeutralButton("Лицензия и источник"){_,_->openSearchPage(song.page)}.setNegativeButton("Отмена",null).setPositiveButton("Скачать"){_,_->
            stemWork("Загрузка свободной записи…",{MusicDownload.fetch(this,song.audio){n->updateWork("Скачивание: "+n+"%")}},discard={file->file.delete()}){file->addDownloadedOnline(file,song.title,song.artist,"Commons · "+song.license+" · "+song.page)}
        }.show()
    }
    private fun renderOnlineResults(){
        val panel=onlineResults?:return
        if(screen!="Загрузки")return
        panel.removeAllViews()
        if(onlineMode=="idle"){
            val intro=column().apply{background=rounded(surface,18);setPadding(dp(12),dp(10),dp(12),dp(10))}
            intro.addView(label("Открой новую музыку",21,Color.WHITE,true))
            intro.addView(label("Послушай запись перед скачиванием. Ищи независимую музыку, разные издания и разрешённые загрузки.",14,muted))
            if(!JamendoCatalog.validClient(jamendoClient()))intro.addView(btn("Подключить Jamendo"){configureJamendo()})
            panel.addView(intro)
            return
        }
        val mode=when(onlineMode){"search"->"Результаты поиска";"popular"->"Популярное за неделю";"latest"->"Последние релизы";"underground"->"Новые имена";else->"Музыка"}
        panel.addView(label(mode,19,Color.WHITE,true))
        if(onlineSources.isNotEmpty())panel.addView(label(onlineSources.entries.joinToString("  ·  "){it.key+": "+it.value},12,muted))
        if(onlineBusy)panel.addView(btn("Остановить поиск"){cancelOnlineLookup()})
        val all=onlineRecordings.map{DiscoveryRank.Entry("MusicBrainz",it.id,it.title,it.artist,it.ms,it.date,it.edition,it.album,it.isrcs)}+
            onlineStore.map{DiscoveryRank.Entry("Apple",it.id,it.title,it.artist,it.ms,it.date,album=it.album)}+
            onlineRows.map{DiscoveryRank.Entry("Audius",it.id,it.title,it.artist,it.seconds*1000L,it.date,downloadable=it.downloadable)}+
            onlineJamendo.map{DiscoveryRank.Entry("Jamendo",it.id,it.title,it.artist,it.seconds*1000L,it.date,album=it.album,downloadable=it.download!=null)}+
            onlineCommons.map{DiscoveryRank.Entry("Commons",it.id,it.title,it.artist,date=it.date,edition=it.license,downloadable=true)}
        val ranked=if(onlineMode=="search")DiscoveryRank.rank(onlineSubmitted,all)else all
        val available=ranked.count{it.downloadable}
        val playable=ranked.count{it.downloadable||onlineListenUrl(it)!=null}
        val filter=row()
        filter.addView(label(if(downloadableOnly)"Можно скачать: "+available else if(playableOnly)"Доступное аудио: "+playable else "Записей: "+ranked.size,13,muted),weight())
        filter.addView(btn(if(downloadableOnly)"Все записи" else "Можно скачать · "+available){downloadableOnly=!downloadableOnly;renderOnlineResults()}.apply{background=rounded(if(downloadableOnly)accent else surface,12);setTextColor(if(downloadableOnly)bg else Color.WHITE)})
        panel.addView(filter)
        val modes=row()
        modes.addView(btn(if(playableOnly)"Показать сведения обо всех версиях" else "Только доступное аудио"){playableOnly=!playableOnly;renderOnlineResults()},weight())
        panel.addView(modes)
        if(onlineSources["Jamendo"]=="Не подключён")panel.addView(btn("Подключить Jamendo · музыка для загрузки"){configureJamendo()})
        val rows=if(downloadableOnly)ranked.filter{it.downloadable}else if(playableOnly)ranked.filter{it.downloadable||onlineListenUrl(it)!=null}else ranked
        if(rows.isEmpty()&&!onlineBusy){
            panel.addView(label(if(downloadableOnly)"В этой выдаче нет записей с разрешённым скачиванием. Посмотри другие источники." else "Совпадений нет. Попробуй другое написание, год, название версии или интернет-поиск.",14,muted))
            if(playableOnly&&!downloadableOnly)panel.addView(btn("Посмотреть сведения о найденных версиях"){playableOnly=false;renderOnlineResults()})
            panel.addView(btn("Другие источники"){onlineSourcesSheet()})
        }
        for(entry in rows){
            val card=column().apply{background=rounded(surface,16);setPadding(dp(10),dp(8),dp(10),dp(8))}
            val line=row()
            val tile=label("♫",22,accent,true).apply{gravity=Gravity.CENTER;background=rounded(bg,12);contentDescription="Аудиозапись"}
            line.addView(tile,LinearLayout.LayoutParams(dp(54),dp(54)).apply{marginEnd=dp(8)})
            val meta=column()
            meta.addView(label(entry.title,16,Color.WHITE,true).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END;setPadding(0,dp(2),0,dp(2))})
            meta.addView(label(entry.artist,13,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END;setPadding(0,dp(2),0,dp(2))})
            val details=DiscoveryRank.label(entry).ifBlank{"Год и версия не указаны"}
            if(details.isNotBlank())meta.addView(label(details,12,muted).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END;setPadding(0,dp(2),0,dp(2))})
            val source=if(entry.source=="Apple")if(onlineMode=="popular")"Apple Music · "+onlineCountry() else "iTunes · "+onlineCountry() else entry.source
            meta.addView(label(listOf(source,if(entry.ms>0)fmt(entry.ms) else "").filter{it.isNotBlank()}.joinToString(" · "),12,accent).apply{setPadding(0,dp(2),0,dp(2))})
            line.addView(meta,weight());line.addView(iconButton(R.drawable.remix_more,"Подробнее о записи"){onlineDetails(entry)})
            line.setOnClickListener{onlineDetails(entry)};meta.setOnClickListener{onlineDetails(entry)}
            card.addView(line)
            if(onlineMode=="search"){
                val evidence=all.filter{DiscoveryRank.evidence(entry,it)!=DiscoveryRank.Evidence.NONE}.map{if(it.source=="Apple")"iTunes" else it.source}.distinct()
                if(evidence.isNotEmpty())card.addView(label("Похожие сведения: "+evidence.joinToString(", ")+" · не проверка аудио",11,muted))
            }
            val controls=row()
            val stream=onlineListenUrl(entry)
            if(stream!=null)controls.addView(btn("Послушать"){showOnlineSample(entry,stream)}.apply{background=rounded(bg,12);setTextColor(Color.WHITE)},weight())
            if(entry.downloadable)controls.addView(btn("Скачать"){
                when(entry.source){
                    "Audius"->onlineRows.firstOrNull{it.id==entry.id&&it.downloadable}?.let{downloadOnlineSong(it)}
                    "Jamendo"->onlineJamendo.firstOrNull{it.id==entry.id&&it.download!=null}?.let{downloadJamendoSong(it)}
                "Commons"->onlineCommons.firstOrNull{it.id==entry.id}?.let{downloadCommonsSong(it)}
                }
            }.apply{background=rounded(bg,12);setTextColor(accent)},weight())
            if(controls.childCount>0)card.addView(controls)
            else if(entry.source=="Apple"){
                val song=onlineStore.firstOrNull{it.id==entry.id}
                if(song!=null)card.addView(btn("Открыть Apple Music / iTunes"){openSearchPage(song.url)}.apply{background=rounded(bg,12);setTextColor(Color.WHITE)})
            }else card.addView(btn("Открыть запись и источники"){onlineDetails(entry)}.apply{background=rounded(bg,12);setTextColor(Color.WHITE)})
            panel.addView(card,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(8)})
        }
        if(onlineSubmitted.isNotBlank())panel.addView(btn("Искать по всему интернету"){webSongSearch(onlineSubmitted,"",false)})
        if(onlineMode=="popular")panel.addView(label("Audius: недельный тренд. Jamendo: популярность за неделю. Apple Music: чарт выбранного региона (сведения). Не единый мировой рейтинг.",12,muted))
        if(onlineMode=="latest")panel.addView(label("Новинки: последние записи Audius и дата релиза Jamendo. Дата загрузки может отличаться от года оригинала.",12,muted))
        if(onlineMode=="underground")panel.addView(label("Audius: underground trending. Jamendo: популярность за неделю среди релизов последних 30 дней.",12,muted))
    }
''')
section('    private fun downloads(){\n        heading("Онлайн")','    private fun onlineDirectDialog(){',r'''    private fun downloads(){
        heading("Онлайн")
        val field=EditText(this).apply{hint="Песня, артист, версия или год";contentDescription="Поиск музыки онлайн";setSingleLine();setText(onlineQuery);filters=arrayOf(android.text.InputFilter.LengthFilter(200))}
        val search=row()
        search.addView(field,weight())
        fun submit(){val q=field.text.toString().trim();if(q.isBlank())toast("Введите название или исполнителя")else{onlineQuery=q;onlineLookup("search",q);(getSystemService(INPUT_METHOD_SERVICE) as? android.view.inputmethod.InputMethodManager)?.hideSoftInputFromWindow(field.windowToken,0)}}
        search.addView(btn("Найти"){submit()}.apply{background=rounded(accent,12);setTextColor(bg)})
        body.addView(search)
        field.imeOptions=android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH
        field.setOnEditorActionListener{_,action,_ ->if(action==android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH){submit();true}else false}
        field.addTextChangedListener(object:TextWatcher{override fun beforeTextChanged(s:CharSequence?,start:Int,count:Int,after:Int){};override fun onTextChanged(s:CharSequence?,start:Int,before:Int,count:Int){onlineQuery=s.toString()};override fun afterTextChanged(s:Editable?){}})
        val explore=row()
        explore.addView(btn("Популярное"){onlineLookup("popular")},weight())
        explore.addView(btn("Новинки"){onlineLookup("latest")},weight())
        body.addView(explore)
        val more=row()
        more.addView(btn("Новые имена"){onlineLookup("underground")},weight())
        more.addView(btn("Регион · "+onlineCountry()){chooseOnlineCountry()},weight())
        body.addView(more)
        body.addView(btn("Распознать текущую песню по звуку"){identifyOnline()}.apply{background=rounded(Color.TRANSPARENT,12)})
        val prefs=getSharedPreferences("online_discovery",MODE_PRIVATE)
        val personalize=prefs.getBoolean("recommendations",false)
        body.addView(btn("Источники и настройки"){sheet("Онлайн",actions=listOf(
            "Подключить Jamendo" to {configureJamendo()},
            "Другие источники и импорт" to {onlineSourcesSheet()},
            (if(personalize)"Выключить рекомендации" else "Включить рекомендации") to {
                if(personalize){prefs.edit().putBoolean("recommendations",false).apply();render()}
                else sheet("Персональные рекомендации","При запросе каталогу отправляется имя часто прослушиваемого исполнителя. История и аудио не отправляются.",listOf("Разрешить" to {prefs.edit().putBoolean("recommendations",true).apply();render()}))
            }
        ))})
        if(personalize)body.addView(btn("Подобрать музыку"){
            val artist=StatsStore.read(this).sortedByDescending{it.playedMs}.asSequence().mapNotNull{libraryIndex.get(it.id)?.artist}.firstOrNull{it.isNotBlank()&&it!="Неизвестный исполнитель"}
            if(artist==null)toast("Пока недостаточно истории")else{onlineQuery=artist.take(200);field.setText(onlineQuery);onlineLookup("search",onlineQuery)}
        })
        val results=column();onlineResults=results;body.addView(results);renderOnlineResults()
        if(stemBusy)body.addView(label(stemStatus,14,accent))
    }
''')
a='override fun onDestroy(){'
assert s.count(a)==1,(a,s.count(a))
s=s.replace(a,a+'closeOnlineSample();onlineGeneration++;cancelOnlineTasks();onlineExecutor?.shutdownNow();onlineExecutor=null;onlineResults=null;')
a='override fun onStop(){'
assert s.count(a)==1,(a,s.count(a))
s=s.replace(a,a+'closeOnlineSample();')
a='    private fun downloadOnlineSong(song:AudiusCatalog.Song){'
b='    private fun identifyOnline(){'
section(a,b,r'''    private fun downloadOnlineSong(song:AudiusCatalog.Song){
        if(stemBusy||!song.downloadable)return
        closeOnlineSample()
        stemWork("Проверка разрешения и загрузка…",{
            val live=AudiusCatalog.getTrack(song.id)?:error("Запись недоступна")
            if(!live.downloadable)error("Источник больше не разрешает скачивание")
            MusicDownload.fetch(this,AudiusCatalog.downloadUrl(live),"Audius"){n->updateWork("Скачивание: "+n+"%")}
        },discard={file->file.delete()}){file->addDownloadedOnline(file,song.title,song.artist)}
    }
''')
p.write_text(s)
for name in ['StoreCatalog.kt','DiscoveryRank.kt','CatalogMediaPolicy.kt','JamendoCatalog.kt','MusicDownload.kt','FreeAudioCatalog.kt']:shutil.copyfile(Path(__file__).parent/name,src/name)
print("PASS: parallel three-source discovery, version-aware ranking, source-specific charts and downloadable-only filter")
