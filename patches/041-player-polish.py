from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';res=root/'app/src/main/res';p=src/'MainActivity.kt';s=p.read_text()
def replace(a,b):
    global s
    assert s.count(a)==1,(a[:120],s.count(a))
    s=s.replace(a,b)
def section(a,b,new):
    global s
    start=s.index(a);end=s.index(b,start)
    s=s[:start]+new+s[end:]
replace('setContentView(root)','val frame=android.widget.FrameLayout(this);drawerHost=frame;frame.addView(root,android.widget.FrameLayout.LayoutParams(-1,-1));setContentView(frame)')
replace('val header=row();mainHeader=header;header.addView(label("REMIX",22,accent,true),weight());','val header=row();mainHeader=header;header.addView(iconButton(R.drawable.remix_menu,"Меню навигации"){openDrawer()});header.addView(label("REMIX",22,accent,true),weight());')
replace('transportControls=controls;bar.addView(controls);root.addView(nav)','transportControls=controls;bar.addView(controls);installLibraryTabs();installDrawer(nav)')
replace('if(screen!="Музыка"){screen="Музыка";render()}else{isEnabled=false;', 'if(::drawerOverlay.isInitialized&&drawerOverlay.visibility==View.VISIBLE){closeDrawer()}else if(screen!="Музыка"){screen="Музыка";render()}else{isEnabled=false;')
replace('val button=btn(name){screen=name;render()}','val button=btn(name){closeDrawer();screen=name;render()}')
replace('    private lateinit var mainHeader:LinearLayout',r'''    private lateinit var drawerHost:android.widget.FrameLayout
    private lateinit var drawerOverlay:android.widget.FrameLayout
    private lateinit var libraryTabs:LinearLayout
    private fun openDrawer(){if(::drawerOverlay.isInitialized){drawerOverlay.setPadding(0,root.paddingTop,0,root.paddingBottom);drawerOverlay.visibility=View.VISIBLE;root.importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS}}
    private fun closeDrawer(){if(::drawerOverlay.isInitialized){drawerOverlay.visibility=View.GONE;root.importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_AUTO}}
    private fun installDrawer(nav:LinearLayout){
        drawerOverlay=android.widget.FrameLayout(this).apply{visibility=View.GONE;setBackgroundColor(0x99000000.toInt());setOnClickListener{closeDrawer()}}
        val panel=column().apply{background=rounded(surface,18);isClickable=true;setPadding(dp(12),dp(16),dp(12),dp(12))}
        val title=row();title.addView(label("REMIX",24,accent,true),weight());title.addView(iconButton(R.drawable.remix_close,"Закрыть меню"){closeDrawer()});panel.addView(title)
        nav.orientation=LinearLayout.VERTICAL
        for(i in 0 until nav.childCount){val v=nav.getChildAt(i) as Button;v.layoutParams=LinearLayout.LayoutParams(-1,dp(52));v.gravity=Gravity.CENTER_VERTICAL or Gravity.START;v.setPadding(dp(16),dp(4),dp(12),dp(4));v.setAutoSizeTextTypeWithDefaults(TextView.AUTO_SIZE_TEXT_TYPE_NONE);v.textSize=16f}
        panel.addView(nav)
        panel.addView(btn("Настройки и память"){closeDrawer();screen="Настройки";render()})
        panel.addView(btn("История"){closeDrawer();screen="История";render()})
        val scroll=ScrollView(this).apply{addView(panel);setBackgroundColor(surface)}
        drawerOverlay.addView(scroll,android.widget.FrameLayout.LayoutParams(dp(minOf(300,resources.configuration.screenWidthDp-48)), -1,Gravity.START))
        drawerHost.addView(drawerOverlay,android.widget.FrameLayout.LayoutParams(-1,-1))
    }
    private fun tabsEnabled()=getSharedPreferences("library_ui",MODE_PRIVATE).getBoolean("category_tabs",true)
    private fun toggleLibraryTabs(){
        val next=!tabsEnabled();getSharedPreferences("library_ui",MODE_PRIVATE).edit().putBoolean("category_tabs",next).apply()
        if(!next){selectedPlaylist=null;category=null;categoryMode=0;shownSongs=100};render()
    }
    private fun folderSheet(){
        val priorMode=categoryMode
        categoryMode=2
        val items=tracks.filter{it.uri==it.group}.map(::categoryValue).distinct().sorted()
        categoryMode=priorMode
        sheet("Папки",if(items.isEmpty())"Нет доступных папок" else "",listOf("Все папки" to {selectedPlaylist=null;categoryMode=2;category=null;shownSongs=100;render()})+items.map{name->name to {selectedPlaylist=null;categoryMode=2;category=name;shownSongs=100;render()}})
    }
    private var artistIndexOwner:Any?=null
    private var artistLabels=emptyMap<String,String>()
    private fun artistPlaylistLabel(t:Track):String{
        if(artistIndexOwner!==libraryIndex){
            artistIndexOwner=libraryIndex
            artistLabels=LyricsMatch.artistPlaylistLabels(tracks.filter{it.uri==it.group}.map{LyricsMatch.query(it.title,it.artist).artist})
        }
        val name=LyricsMatch.query(t.title,t.artist).artist
        return artistLabels[LyricsMatch.artistPlaylistKey(name)]?:"Без исполнителя"
    }
    private fun artistPlaylistSheet(){
        val groups=tracks.filter{it.uri==it.group}.groupingBy(::artistPlaylistLabel).eachCount()
        val entries=groups.entries.sortedWith(compareBy<Map.Entry<String,Int>>{it.key=="Без исполнителя"}.thenBy{it.key.lowercase(java.util.Locale.ROOT)})
        sheet("Исполнители","Автоматические подборки · обновляются при добавлении музыки",
            entries.map{(name,count)->"$name · $count" to {
                selectedPlaylist=null;categoryMode=3;category=name;query="";onlyFavorites=false;shownSongs=100;render()
            }}+listOf("Все песни" to {selectedPlaylist=null;categoryMode=0;category=null;query="";onlyFavorites=false;render()}))
    }
    private fun playlistSheet(){
        val names=playlists.keys.toList()
        sheet("Плейлисты",actions=listOf<Pair<String,()->Unit>>("Все песни" to {selectedPlaylist=null;categoryMode=0;category=null;shownSongs=100;render()},"Новый плейлист" to {newPlaylist()},"По исполнителям" to {artistPlaylistSheet()})+names.map{name->name to {if(name in playlists){selectedPlaylist=name;categoryMode=0;category=null;sortMode=0;shownSongs=100;render()}}}+listOf("Управление плейлистами" to {playlistFilter()}))
    }
    private fun installLibraryTabs(){
        libraryTabs=row()
        val tabs=listOf<Pair<String,()->Unit>>("Песни" to {selectedPlaylist=null;category=null;categoryMode=0;shownSongs=100;render()},"Папки" to {folderSheet()},"Плейлисты" to {playlistSheet()})
        tabs.forEach{(name,action)->libraryTabs.addView(btn(name,action).apply{background=rounded(Color.TRANSPARENT,10);textSize=12f;setSingleLine()},weight())}
        root.addView(libraryTabs)
    }
    private lateinit var mainHeader:LinearLayout''')
replace('filters.addView(btn(selectedPlaylist?:"Плейлисты"){playlistFilter()}.apply{background=rounded(Color.TRANSPARENT,12)},weight())','filters.addView(label(selectedPlaylist?:category?:"Все песни",14,muted),weight())')
replace('"Найти музыку на телефоне" to {requestScan()},','"Найти музыку на телефоне" to {requestScan()},\n            (if(tabsEnabled())"Скрыть папки и плейлисты внизу" else "Показать папки и плейлисты внизу") to {toggleLibraryTabs()},\n            "Плейлисты" to {playlistSheet()},\n            "Папки" to {folderSheet()},')
replace('private fun settingsScreen(){heading("Настройки и память");','private fun settingsScreen(){heading("Настройки и память");body.addView(btn(if(tabsEnabled())"Папки и плейлисты внизу: вкл." else "Папки и плейлисты внизу: выкл."){toggleLibraryTabs()});')
replace('        mainNav.visibility=if(player)View.GONE else View.VISIBLE','''        if(::libraryTabs.isInitialized){libraryTabs.visibility=if(screen=="Музыка"&&tabsEnabled())View.VISIBLE else View.GONE
            if(libraryTabs.visibility==View.VISIBLE){val selected=if(selectedPlaylist!=null)2 else if(categoryMode==2)1 else 0;for(i in 0 until libraryTabs.childCount)(libraryTabs.getChildAt(i) as Button).setTextColor(if(i==selected)accent else muted)}}''')
replace('    private fun lyrics(){',r'''    private fun lyricSearchTargetMs():Long=if(MixerSession.active)(MixerSession.request?.frames?:0L)*1000L/44100L else (controller?.duration?:0L).coerceAtLeast(0)
    private fun lyricSearchCurrent(t:Track,revision:Any?):Boolean{
        val live=libraryIndex.get(t.uri)?:return false
        return !isDestroyed&&lyricRevision(live)==revision&&(libraryIndex.get(MixerSession.request?.source)?:current())?.uri==t.uri
    }
    private fun lyricTimingHint(advice:LyricsMatch.TimingAdvice):String=when(advice.kind){
        LyricsMatch.TimingKind.PLAIN->"Обычный текст"
        LyricsMatch.TimingKind.SAME_LENGTH->"Синхронный · близкая длительность"
        LyricsMatch.TimingKind.UNKNOWN->"Синхронный · длительность не подтверждена"
        LyricsMatch.TimingKind.KNOWN_SPEED, LyricsMatch.TimingKind.POSSIBLE_SPEED->{
            val ratio=advice.ratio?:1.0
            val speed=String.format(java.util.Locale.US,"%.3f",ratio).trimEnd('0').trimEnd('.')
            val direction=if(ratio>1.0)"быстрее" else "медленнее"
            (if(advice.kind==LyricsMatch.TimingKind.KNOWN_SPEED)"Скорость версии: " else "Возможно ")+speed+"× · "+direction
        }
    }
    private fun lyricSearchPanel():LinearLayout=column().apply{
        background=rounded(surface,24);setPadding(dp(18),dp(14),dp(18),dp(16));isFocusableInTouchMode=true
    }
    private fun showLyricPanel(dialog:android.app.Dialog,panel:LinearLayout){
        val scroll=ScrollView(this).apply{isFillViewport=false;addView(panel)}
        dialog.setContentView(scroll);panel.requestFocus()
        dialog.window?.setBackgroundDrawableResource(android.R.color.transparent)
        dialog.show();dialog.window?.apply{setGravity(Gravity.BOTTOM);setLayout(-1,-2);navigationBarColor=surface;setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)}
    }
    private fun manualLyricsSearch(t:Track){
        if(lyricsBusy||stemBusy)return
        val original=libraryIndex.get(t.group)?:t
        val cleaned=LyricsMatch.query(original.title,original.artist)
        val dialog=android.app.Dialog(this)
        val panel=lyricSearchPanel()
        val header=row();header.addView(label("Найти текст песни",21,Color.WHITE,true),weight());header.addView(iconButton(R.drawable.remix_close,"Закрыть меню"){dialog.dismiss()});panel.addView(header)
        panel.addView(label("Поиск внутри плеера · LRCLIB",13,accent))
        fun field(caption:String,value:String):EditText{
            panel.addView(label(caption,13,muted).apply{setPadding(0,dp(10),0,dp(4))})
            return EditText(this).apply{
                hint=caption;setSingleLine();setText(value);setTextColor(Color.WHITE);setHintTextColor(muted);textSize=16f
                minimumHeight=dp(48);setPadding(dp(12),dp(8),dp(12),dp(8));background=rounded(bg,12)
                filters=arrayOf(android.text.InputFilter.LengthFilter(200))
            }.also{panel.addView(it,LinearLayout.LayoutParams(-1,-2))}
        }
        val title=field("Название",cleaned.title);val artist=field("Исполнитель (необязательно)",cleaned.artist)
        panel.addView(label("Поддерживаются русский, английский, транслит и ошибочная раскладка. Каталогу передаются только данные песни, не аудио.",12,muted).apply{setPadding(0,dp(10),0,dp(8))})
        panel.addView(btn("Найти текст"){val q=title.text.toString().trim();val a=artist.text.toString().trim();if(q.isBlank()){title.error="Введите название";return@btn};dialog.dismiss();startLyricSearch(t,q,a)}.apply{background=rounded(accent,12);setTextColor(bg)})
        showLyricPanel(dialog,panel)
    }
    /** Always keep the existing text until the user explicitly saves a draft. */
    private fun saveLyricTiming(t:Track,revision:Any?,before:String,raw:String){
        val live=libraryIndex.get(t.uri)
        if(raw.isBlank()||live==null||!lyricSearchCurrent(t,revision)||rawLyrics(live)!=before){
            toast("Композиция или текст изменились");return
        }
        val old=live.lyrics;live.lyrics=raw
        if(!saveLibrary(true)){live.lyrics=old;reindex();toast("Не удалось сохранить синхронизацию");return}
        render();toast(if(Lrc.parse(raw).isEmpty())"Текст сохранён" else "Синхронизация сохранена")
    }
    /** Re-time the selected audio file, preserving the reference words and avoiding invented timings. */
    private fun autoSyncKnownLyrics(t:Track){
        if(lyricsBusy||stemBusy||MixerSession.active){toast("Остановите микшер или дождитесь текущей обработки");return}
        val duration=lyricSearchTargetMs()
        if(duration<=0||controller?.currentMediaItem?.mediaId!=t.uri){toast("Дождитесь загрузки текущей композиции");return}
        val live=libraryIndex.get(t.uri)?:return
        val before=rawLyrics(live);val revision=lyricRevision(live)
        if(before.isBlank()){findLyricsForTrack(live);return}
        if(!WhisperLocal.available||WhisperLocal.installed(this)==null){
            prepareSubtitleModel(live,revision,before){track->autoSyncKnownLyrics(track)};return
        }
        val parsed=Lrc.parse(before)
        val lines=if(parsed.isNotEmpty())parsed.map{WordLyrics.parse(it).text}else before.lines().filter{it.isNotBlank()}
        if(lines.sumOf{it.length.toLong()}>150000||lines.size>1000){toast("Текст слишком большой для автоматической обработки");return}
        val stem=runCatching{getSharedPreferences("stem_cache",MODE_PRIVATE).getString(live.uri,null)?.let{StemEngine.load(this,it)}}.getOrNull()
        fun start(language:String){
            if(stemBusy||!lyricSearchCurrent(live,revision)||rawLyrics(live)!=before||lyricSearchTargetMs()!=duration){toast("Композиция или текст изменились");return}
            stemWork("Синхронизация по вокалу…",{
                val uri=Uri.parse(live.uri)
                fun align(input:StemEngine.Bundle?):AutoLyricAlignment.Result?{
                    val heard=WhisperLocal.transcribe(this,uri,input,language){updateWork(it)}
                    check(!Thread.currentThread().isInterrupted)
                    val words=Lrc.parse(heard).flatMap{cue->
                        val line=WordLyrics.parse(cue)
                        line.words.mapNotNull{w->
                            if(w.start>=0&&w.end in w.start..line.text.length)line.text.substring(w.start,w.end).takeIf{it.isNotBlank()}?.let{LyricSync.MeasuredWord(w.ms,it)}else null
                        }
                    }
                    val full=AutoLyricAlignment.align(lines,words,duration)
                    if(full?.wordLevel==true)return full
                    // One missed word must not block enrichment of every other matching LRC line.
                    // Keep the existing line starts and all previously marked words.
                    val enriched=if(parsed.isNotEmpty())LyricSync.enrich(before,words)else null
                    if(enriched!=null)return AutoLyricAlignment.Result(enriched.raw,0,parsed.size,false)
                    return full?:AutoLyricAlignment.alignPhrases(lines,Lrc.parse(heard).map{cue->AutoLyricAlignment.MeasuredPhrase(cue.ms,WordLyrics.parse(cue).text)},duration)
                }
                val first=if(stem!=null)align(stem)else align(null)
                if(stem!=null&&first?.wordLevel!=true&&!Thread.currentThread().isInterrupted){
                    val second=align(null)
                    if(second?.wordLevel==true||first==null)second
                    else if(second!=null&&Lrc.parse(second.raw).sumOf{WordLyrics.parse(it).words.size}>Lrc.parse(first.raw).sumOf{WordLyrics.parse(it).words.size})second
                    else first
                }else first
            }){result->
                if(!lyricSearchCurrent(live,revision)||rawLyrics(live)!=before||lyricSearchTargetMs()!=duration)toast("Композиция или текст изменились")
                else if(result==null){
                    if(uiStarted&&screen=="Текст")sheet("Не удалось точно синхронизировать","Исходный текст сохранён. Можно быстро отметить начало каждой строки вручную.",listOf("Разметить строки под музыку" to {manualWordTiming(live,true)}))
                    else toast("Надёжных совпадений недостаточно. Исходный текст сохранён.")
                }
                else{
                    val candidate=Lrc.parse(result.raw)
                    val currentWords=parsed.sumOf{WordLyrics.parse(it).words.size}
                    val candidateWords=candidate.sumOf{WordLyrics.parse(it).words.size}
                    if(candidate.size!=result.lines||candidateWords<currentWords||(result.wordLevel&&candidateWords!=result.words)){
                        toast("Новые метки не улучшают текущий текст")
                    }else{
                        // User explicitly requested synchronization. Commit measured
                        // alignment once, with the original revision guard, rather
                        // than making them confirm the same operation a second time.
                        saveLyricTiming(live,revision,before,result.raw)
                    }
                }
            }
        }
        start(LyricsMatch.referenceLanguage(lines))
    }
    private fun lyricOffsetEditor(t:Track){
        if(lyricsBusy||stemBusy)return
        val before=rawLyrics(t);val revision=lyricRevision(t)
        if(LyricSync.shift(before,0)==null){toast("Сначала нужен синхронный текст");return}
        var delta=0L
        val dialog=android.app.Dialog(this);val panel=lyricSearchPanel();val header=row()
        header.addView(label("Задержка текста",21,Color.WHITE,true),weight());header.addView(iconButton(R.drawable.remix_close,"Закрыть меню"){dialog.dismiss()});panel.addView(header)
        panel.addView(label("Если текст появляется раньше вокала — сдвиньте позже. Если запаздывает — раньше.",14,muted))
        val value=label("0 мс",28,accent,true).apply{gravity=Gravity.CENTER;setPadding(0,dp(14),0,dp(14))};panel.addView(value)
        val sample=label("",15,Color.WHITE);panel.addView(sample)
        val parsed=Lrc.parse(before)
        fun refresh(){
            value.text=(if(delta>0)"+" else "")+delta+" мс"
            val first=parsed.firstOrNull{WordLyrics.parse(it).text.isNotBlank()}
            sample.text=if(first==null)"" else LyricSync.stamp(first.ms)+" → "+LyricSync.stamp((first.ms+delta).coerceIn(0,86_400_000L))+"\n"+WordLyrics.parse(first).text
        }
        fun adjust(step:Long){delta=(delta+step).coerceIn(-120_000L,120_000L);refresh()}
        for(amount in listOf(100L,500L,2000L)){
            val controls=row()
            controls.addView(btn("Раньше на "+amount+" мс"){adjust(-amount)},weight())
            controls.addView(btn("Позже на "+amount+" мс"){adjust(amount)},weight());panel.addView(controls)
        }
        panel.addView(btn("Сбросить поправку"){delta=0;refresh()})
        panel.addView(label("Поправка затрагивает строки и слова. Отметки раньше начала файла будут ограничены нулём.",12,muted))
        panel.addView(btn("Сохранить поправку"){
            if(delta==0L){dialog.dismiss();return@btn}
            val adjusted=LyricSync.shift(before,delta)
            if(adjusted==null){toast("Не удалось применить поправку");return@btn}
            dialog.dismiss();saveLyricTiming(t,revision,before,adjusted)
        }.apply{background=rounded(accent,12);setTextColor(bg)})
        refresh();showLyricPanel(dialog,panel)
    }
    private fun manualWordTiming(t:Track,byLine:Boolean=false){
        if(lyricsBusy||stemBusy||MixerSession.active){toast("Остановите микшер или текущую обработку");return}
        val p=controller?:return
        val duration=p.duration
        if(duration<=0||p.currentMediaItem?.mediaId!=t.uri||!p.isCurrentMediaItemSeekable){toast("Дождитесь загрузки текущей композиции");return}
        val before=rawLyrics(t);val revision=lyricRevision(t)
        val parsed=Lrc.parse(before)
        val lines=if(parsed.isNotEmpty())parsed.map{WordLyrics.parse(it).text}else before.lines()
        val session=runCatching{LyricSync.Session(lines,duration,byLine)}.getOrElse{toast("Нужен непустой текст допустимого размера");return}
        val dialog=android.app.Dialog(this);val panel=lyricSearchPanel();val header=row()
        header.addView(label(if(byLine)"Синхронизация по строкам" else "Синхронизация по словам",20,Color.WHITE,true),weight());header.addView(iconButton(R.drawable.remix_close,"Закрыть меню"){dialog.dismiss()});panel.addView(header)
        panel.addView(label(if(byLine)"Слушайте песню и отмечайте начало каждой строки. Одно нажатие на строку." else "Слушайте песню и отмечайте начало каждого слова. Отметки берутся из позиции аудио, а не угадываются по длине строки.",13,muted))
        val progress=label("",13,accent);panel.addView(progress)
        val line=label("",18,Color.WHITE,true).apply{setPadding(0,dp(12),0,dp(10))};panel.addView(line)
        val word=label("",30,accent,true).apply{gravity=Gravity.CENTER;setPadding(0,dp(10),0,dp(14));background=rounded(bg,14)};panel.addView(word)
        val status=label("",13,muted);panel.addView(status)
        fun valid()=lyricSearchCurrent(t,revision)&&controller===p&&!MixerSession.active&&p.currentMediaItem?.mediaId==t.uri&&p.duration==duration&&rawLyrics(t)==before
        fun guarded(action:()->Unit){if(valid())action() else {dialog.dismiss();toast("Композиция или текст изменились")}}
        lateinit var mark:Button
        lateinit var undo:Button
        lateinit var finish:Button
        fun refresh(){
            progress.text="Отмечено: "+session.count+" / "+session.total
            line.text=if(byLine){if(session.count==session.total)"Все строки отмечены" else "Следующая строка"}else session.currentLine?:"Все слова отмечены"
            word.text=session.nextWord?:"Готово"
            status.text=session.last?.let{"Последняя отметка: "+LyricSync.stamp(it)}?:(if(byLine)"Нажмите в момент начала первой строки" else "Нажмите в момент начала первого слова")
            mark.isEnabled=session.count<session.total;undo.isEnabled=session.count>0;finish.isEnabled=session.count==session.total
        }
        val playback=row()
        playback.addView(btn("К началу"){guarded{p.seekTo(0L)}},weight())
        playback.addView(btn("−5 с"){guarded{p.seekTo((p.currentPosition-5000L).coerceAtLeast(0))}},weight())
        playback.addView(btn("Пуск / пауза"){guarded{if(p.isPlaying)p.pause()else p.play()}},weight());panel.addView(playback)
        mark=btn(if(byLine)"Отметить строку" else "Отметить слово"){guarded{if(session.mark(p.currentPosition)){refresh()}else toast("Отметка должна быть позже предыдущей")}}.apply{minimumHeight=dp(64);background=rounded(accent,14);setTextColor(bg)}
        panel.addView(mark)
        undo=btn(if(byLine)"Отменить последнюю строку" else "Отменить последнее слово"){guarded{session.undo()?.let{p.pause();p.seekTo((it-1000L).coerceAtLeast(0))};refresh()}};panel.addView(undo)
        finish=btn("Сохранить синхронизацию"){
            guarded{
                val raw=session.build()?:return@guarded
                dialog.dismiss()
                if(byLine&&parsed.any{WordLyrics.parse(it).words.isNotEmpty()})
                    sheet("Заменить разметку по словам?","Новая разметка содержит только начало строк. Существующие отметки слов будут заменены.",listOf("Сохранить строки" to {saveLyricTiming(t,revision,before,raw)}))
                else saveLyricTiming(t,revision,before,raw)
            }
        };panel.addView(finish)
        panel.addView(label("Закрытие редактора не изменяет исходный текст. Для повторной отметки используйте отмену.",12,muted))
        refresh();showLyricPanel(dialog,panel)
    }
    /** One explicit download confirmation; continue the original request when
     * the model is ready, rather than asking the user to start it again. */
    private fun prepareSubtitleModel(t:Track,revision:Any?,before:String,ready:(Track)->Unit){
        if(!lyricSearchCurrent(t,revision)||rawLyrics(t)!=before||stemBusy||lyricsBusy||MixerSession.active)return
        if(!WhisperLocal.available){toast("Распознавание недоступно на этом устройстве");return}
        val am=getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        fun memory()=android.app.ActivityManager.MemoryInfo().also{am.getMemoryInfo(it)}
        val mem=memory()
        val best=WhisperModelSpec.recommendRussian(mem.availMem,mem.lowMemory,filesDir.usableSpace,null)
        val actions=mutableListOf<Pair<String,()->Unit>>()
        if(best!=null)actions.add(("Скачать и продолжить · "+best.size/1_000_000+" МБ") to download@{
            if(!lyricSearchCurrent(t,revision)||rawLyrics(t)!=before||stemBusy||lyricsBusy||MixerSession.active)return@download
            val fresh=memory()
            if(WhisperModelSpec.fit(best,fresh.availMem,fresh.lowMemory,filesDir.usableSpace,null)!=WhisperModelSpec.Fit.READY){
                toast("Недостаточно свободной памяти или места");return@download
            }
            stemWork("Подготовка субтитров · модель…",{WhisperLocal.download(this,best){updateWork("Загрузка модели: $it%")}}){_->
                handler.post{
                    val live=libraryIndex.get(t.uri)
                    if(live!=null&&lyricSearchCurrent(live,revision)&&rawLyrics(live)==before&&!MixerSession.active&&!isDestroyed)ready(live)
                    else toast("Модель готова. Композиция изменилась.")
                }
            }
        })
        actions.add("Выбрать другую модель" to {whisperModelDialog()})
        if(before.isNotBlank())actions.add("Оставить текст без синхронизации" to {})
        sheet("Подготовить ИИ для субтитров",if(best==null)"Недостаточно ресурсов для рекомендованной модели. Можно оставить слова или выбрать другую модель вручную." else "Рекомендуемая модель: "+best.title+". Скачивается один раз; аудио остаётся на телефоне. После загрузки обработка продолжится автоматически. Точность пения не гарантирована.",actions)
    }
    private fun findLyricsForTrack(t:Track){
        if(lyricsBusy&&autoSubtitleGate.request(subtitleRequestKey(t))){render();return}
        val original=libraryIndex.get(t.group)?:t
        val cleaned=LyricsMatch.query(original.title,original.artist)
        if(cleaned.title.isBlank())manualLyricsSearch(t) else startLyricSearch(t,cleaned.title,cleaned.artist)
    }
    private fun startLyricSearch(t:Track,title:String,artist:String){
        if(lyricsBusy){toast("Поиск текста уже выполняется");return}
        if(stemBusy||title.isBlank())return
        val rev=lyricRevision(t);val before=rawLyrics(t);lyricsBusy=true
        val targetMs=lyricSearchTargetMs()
        val ratio=libraryIndex.get(t.uri)?.tempoRatio?.takeIf{it.isFinite()&&it in .5..2.0}?:1.0
        val expectedSeconds=kotlin.math.round(targetMs*ratio/1000.0).toLong().takeIf{it>0}
        val loading=android.app.Dialog(this)
        val cancelled=java.util.concurrent.atomic.AtomicBoolean(false)
        loading.setOnDismissListener{cancelled.set(true)}
        val panel=lyricSearchPanel();val header=row()
        header.addView(label("Ищем текст песни",20,Color.WHITE,true),weight())
        header.addView(iconButton(R.drawable.remix_close,"Отменить поиск"){loading.dismiss()});panel.addView(header)
        val status=row();status.gravity=Gravity.CENTER_VERTICAL
        status.addView(android.widget.ProgressBar(this),LinearLayout.LayoutParams(dp(32),dp(32)).apply{marginEnd=dp(12)})
        status.addView(label(title,15,Color.WHITE,true),weight());panel.addView(status)
        panel.addView(label("Сначала точная версия и длительность, затем оригинал и варианты написания…",13,muted))
        showLyricPanel(loading,panel)
        io.execute{
            val result=runCatching{LyricsLookup.searchDetailed(title,artist,expectedSeconds){cancelled.get()}}
            runOnUiThread{
                if(!isDestroyed){
                    lyricsBusy=false
                    val visible=loading.isShowing;loading.dismiss()
                    if(visible&&uiStarted&&screen=="Текст"&&lyricSearchCurrent(t,rev)){
                        result.onSuccess{found->
                            val rows=found.rows
                            if(rows.isEmpty())sheet("Текст не найден","Попробуйте другое название или исполнителя.",listOf("Изменить запрос" to {manualLyricsSearch(t)}))
                            else{
                                val q=LyricsMatch.query(title,artist)
                                val index=if(found.incomplete||expectedSeconds==null||q.artist.isBlank())null else LyricsMatch.choose(q,expectedSeconds,rows.map{LyricsMatch.Candidate(it.title,it.artist,it.seconds,it.synced!=null)})
                                val exact=index?.let{rows[it]}?.takeIf{kotlin.math.abs(it.seconds-expectedSeconds!!)<=1}
                                val advice=exact?.let{LyricsMatch.timingAdvice(it.seconds,targetMs,it.synced!=null,libraryIndex.get(t.uri)?.tempoRatio)}
                                if(exact?.synced!=null&&before.isBlank()&&rawLyrics(t)==before&&lyricSearchTargetMs()==targetMs&&advice?.kind in listOf(LyricsMatch.TimingKind.SAME_LENGTH,LyricsMatch.TimingKind.KNOWN_SPEED)){
                                    val raw=if(advice?.kind==LyricsMatch.TimingKind.KNOWN_SPEED)TimeStretch.lyrics(exact.synced,advice.ratio!!)else exact.synced
                                    saveLyricTiming(t,rev,before,raw)
                                }else if(exact!=null)previewLyricResult(t,rev,exact){showLyricSearchResults(t,rev,title,artist,rows,found.incomplete)}
                                else if(before.isBlank()&&rawLyrics(t)==before){
                                    val words=if(found.incomplete)null else LyricsMatch.consensusReference(q,rows.map{LyricsMatch.Candidate(it.title,it.artist,it.seconds,it.synced!=null)},rows.map{it.plain?:it.synced?.let{raw->Lrc.parse(raw).joinToString("\n"){cue->WordLyrics.parse(cue).text}}})
                                    // Never fall back to blind ASR when catalogue matches need a human choice.
                                    if(words!=null){
                                        // Save verified-by-consensus words first. Cancellation, absent models,
                                        // or failed alignment must not discard a successful text search.
                                        saveLyricTiming(t,rev,before,words)
                                        val live=libraryIndex.get(t.uri)
                                        if(live!=null&&live.lyrics==words&&lyricSearchCurrent(live,lyricRevision(live)))autoSyncKnownLyrics(live)
                                    }else showLyricSearchResults(t,rev,title,artist,rows,found.incomplete)
                                }else showLyricSearchResults(t,rev,title,artist,rows,found.incomplete)
                            }
                        }.onFailure{sheet("Поиск недоступен","Проверьте подключение к интернету и повторите запрос.",listOf("Повторить поиск" to {startLyricSearch(t,title,artist)},"Изменить запрос" to {manualLyricsSearch(t)}))}
                    }
                }
            }
        }
    }
    private fun lyricFallback(t:Track,revision:Any?,title:String,artist:String,incomplete:Boolean){
        if(!lyricSearchCurrent(t,revision))return
        if(!incomplete&&rawLyrics(t).isBlank()&&!MixerSession.active&&lyricSearchTargetMs()>0){
            recognizeMissingLyrics(t,revision);return
        }
        sheet(if(incomplete)"Поиск не завершён" else "Синхронный текст не найден",
            "Проверены название, исполнитель и варианты записи. Можно получить черновик субтитров непосредственно из этого аудиофайла; текст не будет придуман по названию.",
            listOf("Распознать аудио на телефоне" to {recognizeMissingLyrics(t,revision)},
                "Повторить поиск" to {startLyricSearch(t,title,artist)},
                "Изменить запрос" to {manualLyricsSearch(t)}))
    }
    private fun canRecognizeMissingLyrics(t:Track,revision:Any?)=
        !stemBusy&&!lyricsBusy&&!MixerSession.active&&lyricSearchCurrent(t,revision)&&WhisperLocal.available&&WhisperLocal.installed(this)!=null&&lyricSearchTargetMs()>0
    private fun recognizeMissingLyrics(t:Track,revision:Any?,knownText:String?=null){
        if(stemBusy||lyricsBusy||!lyricSearchCurrent(t,revision)||MixerSession.active)return
        if(!WhisperLocal.available||WhisperLocal.installed(this)==null){
            prepareSubtitleModel(t,revision,rawLyrics(t)){track->recognizeMissingLyrics(track,lyricRevision(track),knownText)};return
        }
        val before=rawLyrics(t)
        val language=if(t.title.any{it in 'А'..'я'||it=='Ё'||it=='ё'})"ru" else "auto"
        val duration=lyricSearchTargetMs()
        if(duration<=0||controller?.currentMediaItem?.mediaId!=t.uri){toast("Дождитесь загрузки текущей композиции");return}
        val known=knownText.orEmpty().lines().filter{it.isNotBlank()}.takeIf{it.size<=1000&&it.sumOf{line->line.length.toLong()}<=150000&&it.isNotEmpty()}
        stemWork("Распознаём текст текущего аудиофайла…",{
            val uri=Uri.parse(t.uri)
            val stem=runCatching{getSharedPreferences("stem_cache",MODE_PRIVATE).getString(t.uri,null)?.let{StemEngine.load(this,it)}}.getOrNull()
            fun transcribe(input:StemEngine.Bundle?):String{
                check(!Thread.currentThread().isInterrupted)
                return WhisperLocal.transcribe(this,uri,input,language){updateWork((if(input==null)"Микс · " else "Вокал · ")+it)}
            }
            fun align(raw:String):AutoLyricAlignment.Result?{
                check(!Thread.currentThread().isInterrupted)
                val measured=if(known==null)emptyList()else Lrc.parse(raw).flatMap{cue->
                val line=WordLyrics.parse(cue)
                line.words.mapNotNull{w->
                    if(w.start>=0&&w.end in w.start..line.text.length)line.text.substring(w.start,w.end).takeIf{it.isNotBlank()}?.let{LyricSync.MeasuredWord(w.ms,it)}else null
                }
            }
                return known?.let{AutoLyricAlignment.align(it,measured,duration)?:AutoLyricAlignment.alignPhrases(it,Lrc.parse(raw).map{cue->AutoLyricAlignment.MeasuredPhrase(cue.ms,WordLyrics.parse(cue).text)},duration)}
            }
            val first=transcribe(stem)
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
            }
        }){result->
            val raw=result.first;val aligned=result.second
            if(!lyricSearchCurrent(t,revision)||rawLyrics(t)!=before||lyricSearchTargetMs()!=duration){toast("Композиция или текст изменились")}
            else if(aligned!=null&&before.isBlank()&&Lrc.parse(aligned.raw).size==aligned.lines){saveLyricTiming(t,revision,before,aligned.raw)}
            else if(known!=null){
                // If alignment fails, preserve reference words rather than ASR guesses.
                val reference=known.joinToString("\n")
                if(before.isBlank()&&screen=="Текст"&&uiStarted)
                    sheet("Текст найден · синхронизация не подтверждена","Слова найдены, но временные метки не удалось надёжно сопоставить. Сохраним текст без ложных таймингов?",listOf("Сохранить текст без таймингов" to {saveLyricTiming(t,revision,before,reference)}))
                else if(before.isBlank())saveLyricTiming(t,revision,before,reference)
                else toast("Исходный текст сохранён; точные тайминги не подтверждены")
            }
            else if(Lrc.parse(raw).isEmpty())toast("Не удалось распознать слова")
            else if(screen!="Текст"||!uiStarted){
                // Navigating to the player to change an effect must not throw
                // away an expensive completed transcript. Preserve it as a draft.
                val live=libraryIndex.get(t.uri)
                if(live!=null&&before.isBlank()){
                    val old=live.lyrics;live.lyrics=raw
                    if(!saveLibrary(true)){live.lyrics=old;reindex();toast("Не удалось сохранить черновик")}
                    else toast("Черновик субтитров сохранён; проверьте слова")
                }else toast("Распознавание завершено; существующий текст сохранён")
            }
            else{
                val preview=Lrc.parse(raw).take(8).joinToString("\n"){WordLyrics.parse(it).text}
                sheet("Черновик субтитров",preview+"\n\nТайминги получены из аудио. Проверьте слова при прослушивании.",listOf("Сохранить субтитры" to {saveLyricTiming(t,revision,before,raw)}))
            }
        }
    }
    private fun showLyricSearchResults(t:Track,revision:Any?,title:String,artist:String,rows:List<LyricsLookup.Result>,incomplete:Boolean=false){
        if(!lyricSearchCurrent(t,revision))return
        val dialog=android.app.Dialog(this);val panel=lyricSearchPanel()
        val header=row();header.addView(label("Результаты поиска",21,Color.WHITE,true),weight());header.addView(iconButton(R.drawable.remix_close,"Закрыть меню"){dialog.dismiss()});panel.addView(header)
        val ms=lyricSearchTargetMs()
        val known=libraryIndex.get(t.uri)?.tempoRatio
        val order=LyricsMatch.manualOrder(LyricsMatch.query(title,artist),ms,known,rows.map{LyricsMatch.Candidate(it.title,it.artist,it.seconds,it.synced!=null)})
        panel.addView(label(title+(if(artist.isBlank())"" else " · "+artist)+"\nНайдено: "+rows.size+(if(ms>0)" · ваш файл "+fmt(ms) else ""),13,muted).apply{setPadding(0,0,0,dp(12))})
        if(incomplete)panel.addView(label("Поиск завершён не полностью. Доступны уже найденные записи.",13,muted).apply{setPadding(0,0,0,dp(8))})
        for(i in order){
            val r=rows[i];val advice=LyricsMatch.timingAdvice(r.seconds,ms,r.synced!=null,known)
            val item=column().apply{
                minimumHeight=dp(48);setPadding(dp(12),dp(10),dp(12),dp(10))
                background=android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(0x22FFFFFF),rounded(bg,14),rounded(Color.WHITE,14))
                isClickable=true;isFocusable=true
                setOnClickListener{dialog.dismiss();previewLyricResult(t,revision,r){showLyricSearchResults(t,revision,title,artist,rows,incomplete)}}
            }
            val top=row();top.addView(label(r.title,16,Color.WHITE,true).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END},weight())
            top.addView(label(if(r.seconds>0)fmt(r.seconds*1000L)else "—",12,muted));item.addView(top)
            item.addView(label(r.artist.ifBlank{"Исполнитель неизвестен"},13,muted).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END})
            item.addView(label(lyricTimingHint(advice),13,if(r.synced!=null)accent else muted).apply{setPadding(0,dp(6),0,0)})
            panel.addView(item,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(8)})
        }
        panel.addView(btn("Изменить запрос"){dialog.dismiss();manualLyricsSearch(t)})
        panel.addView(label("Разница длительности может означать другой монтаж, а не только скорость. Тайминги изменяются лишь при подтверждении.",12,muted))
        showLyricPanel(dialog,panel)
    }
    private fun previewLyricResult(t:Track,revision:Any?,r:LyricsLookup.Result,back:()->Unit){
        if(!lyricSearchCurrent(t,revision)){toast("Композиция или текст изменились");return}
        val dialog=android.app.Dialog(this);val panel=lyricSearchPanel()
        val header=row();header.addView(label("Предпросмотр текста",21,Color.WHITE,true),weight());header.addView(iconButton(R.drawable.remix_close,"Закрыть меню"){dialog.dismiss()});panel.addView(header)
        panel.addView(label(r.title,18,Color.WHITE,true))
        panel.addView(label(r.artist.ifBlank{"Исполнитель неизвестен"},14,muted))
        val advice=LyricsMatch.timingAdvice(r.seconds,lyricSearchTargetMs(),r.synced!=null,libraryIndex.get(t.uri)?.tempoRatio)
        panel.addView(label(lyricTimingHint(advice),13,accent).apply{setPadding(0,dp(8),0,dp(10))})
        val plain=r.synced?.let{Lrc.parse(it).joinToString("\n"){line->WordLyrics.parse(line).text}}?.takeIf{it.isNotBlank()}?:r.plain.orEmpty()
        val excerpt=plain.lineSequence().filter{it.isNotBlank()}.take(8).joinToString("\n").take(1200)
        panel.addView(label("Первые строки",12,muted))
        val textView=label(excerpt,17,Color.WHITE).apply{maxLines=8;ellipsize=android.text.TextUtils.TruncateAt.END;setLineSpacing(dp(4).toFloat(),1f);setPadding(dp(12),dp(12),dp(12),dp(12));background=rounded(bg,14)}
        panel.addView(textView,LinearLayout.LayoutParams(-1,-2))
        panel.addView(btn("Использовать этот текст"){dialog.dismiss();chooseLyricResult(t,revision,r)}.apply{background=rounded(accent,12);setTextColor(bg)})
        panel.addView(btn("К результатам поиска"){dialog.dismiss();back()})
        showLyricPanel(dialog,panel)
    }
    private fun chooseLyricResult(t:Track,revision:Any?,r:LyricsLookup.Result){
        if(!lyricSearchCurrent(t,revision)){toast("Композиция или текст изменились");return}
        val ms=lyricSearchTargetMs();val known=libraryIndex.get(t.uri)?.tempoRatio
        val synced=r.synced
        val plain=r.plain?:synced?.let{Lrc.parse(it).joinToString("\n"){line->WordLyrics.parse(line).text}}.orEmpty()
        fun commit(raw:String):Boolean{
            val live=libraryIndex.get(t.uri)
            if(raw.isBlank()||live==null||!lyricSearchCurrent(t,revision)){toast("Композиция или текст изменились");return false}
            val old=live.lyrics;live.lyrics=raw
            if(!saveLibrary(true)){live.lyrics=old;reindex();toast("Не удалось сохранить текст");return false}
            render();return true
        }
        val advice=LyricsMatch.timingAdvice(r.seconds,ms,synced!=null,known)
        if(synced==null){
            sheet("Найден текст без таймингов","Можно сохранить слова и запустить автоматическую синхронизацию по текущему аудиофайлу.",listOf(
                "Сохранить и синхронизировать" to {
                    if(lyricSearchCurrent(t,revision)&&plain.isNotBlank()){
                        if(commit(plain))libraryIndex.get(t.uri)?.let{autoSyncKnownLyrics(it)}
                    }
                },
                "Только сохранить текст" to {commit(plain)}
            ));return
        }
        if(advice.kind==LyricsMatch.TimingKind.SAME_LENGTH){commit(synced);return}
        val actions=mutableListOf<Pair<String,()->Unit>>()
        val ratio=advice.ratio
        if(ratio!=null)actions.add((if(advice.kind==LyricsMatch.TimingKind.KNOWN_SPEED)"Применить скорость этой версии: " else "Та же запись — подстроить тайминги: ")+lyricTimingHint(advice) to {if(lyricSearchTargetMs()==ms)commit(TimeStretch.lyrics(synced,ratio))else toast("Длительность изменилась; выберите запись снова")})
        if(plain.isNotBlank()){
            actions.add("Синхронизировать с моим аудиофайлом" to {if(commit(plain))libraryIndex.get(t.uri)?.let{autoSyncKnownLyrics(it)}})
            actions.add("Сохранить текст без таймингов" to {commit(plain)})
        }
        actions.add("Использовать исходные тайминги без изменений" to {commit(synced)})
        sheet("Синхронизация текста","Каталог: "+fmt(r.seconds*1000L)+" · ваш файл: "+fmt(ms)+". Подтвердите, что это одна и та же полная запись без изменённых куплетов и пауз.",actions)
    }
    private fun lyrics(){''')
section('    private fun whisperModelDialog(){','    private fun recognizeWhisper(',r'''    private fun whisperModelDialog(){
        if(stemBusy)return
        if(!WhisperLocal.available){toast("Whisper не включён в сборку");return}
        val active=WhisperLocal.installed(this)
        val am=getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        fun memory()=android.app.ActivityManager.MemoryInfo().also{am.getMemoryInfo(it)}
        val info=memory();val disk=filesDir.usableSpace
        val recommendation=WhisperModelSpec.recommendRussian(info.availMem,info.lowMemory,disk,active?.id)
        fun fit(spec:WhisperModelSpec.Model,m:android.app.ActivityManager.MemoryInfo=info)=WhisperModelSpec.fit(spec,m.availMem,m.lowMemory,filesDir.usableSpace,WhisperLocal.installed(this)?.id)
        fun reason(f:WhisperModelSpec.Fit)=when(f){
            WhisperModelSpec.Fit.READY->"По оценке, ресурсов достаточно"
            WhisperModelSpec.Fit.LOW_RAM->"Мало свободной ОЗУ"
            WhisperModelSpec.Fit.LOW_STORAGE->"Мало места для загрузки"
        }
        val models=WhisperModelSpec.models.sortedWith(compareBy<WhisperModelSpec.Model>{if(it.id==active?.id)0 else if(it.id==recommendation?.id)1 else if(fit(it)==WhisperModelSpec.Fit.READY)2 else 3}.thenBy{it.size})
        val actions=models.map{spec->
            val prefix=when(spec.id){active?.id->"✓ ";recommendation?.id->"Подходит · ";else->""}
            val suffix=(if(spec.weakRussian)" · черновик RU" else "")+(if(fit(spec)!=WhisperModelSpec.Fit.READY)" · "+reason(fit(spec))else "")
            (prefix+spec.title+suffix) to {
                val current=WhisperLocal.installed(this)
                val fresh=memory()
                val state=fit(spec,fresh)
                val summary=spec.description+"\n"+spec.russianAdvice+" (синтетическая речь, не пение).\n"+reason(state)+". Нужно свободной ОЗУ: около "+(spec.minFreeRam/1048576)+" МиБ. Аудио остаётся на устройстве."
                val choices=when{
                    current?.id==spec.id->listOf<Pair<String,()->Unit>>("К списку моделей" to {whisperModelDialog()})
                    state!=WhisperModelSpec.Fit.READY->listOf<Pair<String,()->Unit>>("Проверить память снова" to {whisperModelDialog()})
                    else->listOf<Pair<String,()->Unit>>("Скачать и активировать" to {
                        if(!stemBusy){
                            val latest=memory()
                            if(fit(spec,latest)!=WhisperModelSpec.Fit.READY)toast("Недостаточно памяти; проверьте снова")
                            else stemWork("Загрузка Whisper…",{WhisperLocal.download(this,spec){updateWork("Whisper: $it%")}}){id->toast("Whisper $id установлен");render()}
                        }
                    })
                }
                sheet(spec.title,summary,choices)
            }
        }
        val summary="Установлена: "+(active?.title?:"нет")+"\nСвободно ОЗУ: "+(info.availMem/1048576)+" МиБ · место: "+(disk/1048576)+" МиБ\n"+(recommendation?.let{"Для русского: "+it.id+" (прошла базовый тест речи; пение не проверено)"}?:"Нет модели с подтверждённым базовым порогом RU и достаточными ресурсами. Лёгкие модели доступны как черновик.")
        sheet("Распознавание вокала",summary,actions+listOf("Импорт файла" to {whisperPicker.launch(arrayOf("*/*"))}))
    }
''')
replace('time=label("0:00 / 0:00",12,muted);bar.addView(time);addQuickEffects()', 'time=label("0:00",12,muted);timeEnd=label("0:00",12,muted);timeRow=row();timeRow.addView(time,weight());timeRow.addView(timeEnd);bar.addView(timeRow);addQuickEffects()')
replace('    private lateinit var libraryTabs:LinearLayout','    private lateinit var libraryTabs:LinearLayout\n    private lateinit var timeRow:LinearLayout\n    private lateinit var timeEnd:TextView')
replace('time.visibility=if(full)View.VISIBLE else View.GONE','timeRow.visibility=if(full)View.VISIBLE else View.GONE')
replace('setTextChanged(time,"${fmt(pos)} / ${fmt(dur)}")','run{setTextChanged(time,fmt(pos));setTextChanged(timeEnd,fmt(dur))}')
replace('setTextChanged(time,"${fmt(preview)} / ${fmt(duration)}")','run{setTextChanged(time,fmt(preview));setTextChanged(timeEnd,fmt(duration))}')
# QA44 recovery: reuse the preview callback already wired by patch 038.
replace('WaveReader.read(app,Uri.parse(uri)){values,ready->','WaveDiskCache.readOrDecode(app,Uri.parse(uri)){values,ready->')
# QA98: obsolete identity replacement removed; wave retry owns this block.
# Preserve the original manual recognition flow and add an explicitly requested
# one-shot stronger Russian model. Do not overwrite the existing installed weights.
start=s.index('    private fun recognizeWhisper(');end=s.index('\n    private fun ',start+10)
part=s[start:end]
anchor='.setPositiveButton("Распознать"){'
assert part.count(anchor)==1
part=part.replace(anchor,r'''.apply{if(codes[i] in listOf("ru","en","auto")){setMessage("Для песни результат зависит от модели и входа. Точный текст не гарантирован. Аудио остаётся на устройстве.");setNeutralButton("Варианты качества…"){_,_->recognizeWhisperQuality(t,original,stem,before,targetBefore,codes[i])}}}.setPositiveButton(if(codes[i] in listOf("ru","auto")&&WhisperLocal.installed(this@MainActivity)?.weakRussian==true)"Черновик" else "Распознать"){''')
s=s[:start]+part+s[end:]
helper=r'''
    private fun recognizeWhisperQuality(t:Track,original:Track,stem:StemEngine.Bundle?,before:String,targetBefore:String,language:String){
        if(stemBusy)return
        val currentModel=WhisperLocal.installed(this)?:return
        val am=getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        fun memory()=android.app.ActivityManager.MemoryInfo().also{am.getMemoryInfo(it)}
        val info=memory()
        val options=WhisperModelSpec.musicOptions(currentModel,info.availMem,info.lowMemory,filesDir.usableSpace)
        if(options.isEmpty()&&stem==null){toast("Нет доступной более сильной модели или выделенного вокала");return}
        fun unchanged()=tracks.contains(original)&&original.lyrics==before&&WhisperLocal.installed(this)==currentModel
        fun saveCandidate(raw:String,tag:String){
            if(!unchanged()){toast("Текст или песня изменились; черновик не сохранён");return}
            if(Lrc.parse(raw).none{WordLyrics.parse(it).text.isNotBlank()}){toast("Нет распознанных слов");return}
            original.lyrics=raw
            if(t!==original&&tracks.contains(t)&&t.lyrics==targetBefore&&t.group==original.uri&&t.tempoRatio!=null)t.lyrics=TimeStretch.lyrics(raw,t.tempoRatio!!)
            save();toast("Черновик "+tag+" сохранён")
        }
        fun preview(candidates:List<Pair<String,String>>){
            if(!unchanged()){toast("Текст или песня изменились");return}
            val valid=candidates.filter{(_,raw)->Lrc.parse(raw).any{WordLyrics.parse(it).text.isNotBlank()}}
            if(valid.isEmpty()){toast("Ни один вариант не содержит распознанных слов");return}
            val actions=valid.flatMap{(tag,raw)->
                val previewAction=tag to {
                    val lines=Lrc.parse(raw)
                    val full=lines.joinToString("\n"){WordLyrics.parse(it).text}
                    sheet(tag,full.take(12000)+(if(full.length>12000)"\n… (предпросмотр сокращён)" else ""),listOf("Сохранить этот черновик" to {saveCandidate(raw,tag)}))
                }
                val enrichAction=("Совместить с прежним текстом · "+tag) to {
                    if(!unchanged()){toast("Текст или песня изменились")}
                    else{
                        val measured=Lrc.parse(raw).flatMap{cue->
                            val line=WordLyrics.parse(cue)
                            line.words.mapNotNull{w->
                                if(w.start>=0&&w.end in w.start..line.text.length)line.text.substring(w.start,w.end).takeIf{it.isNotBlank()}?.let{LyricSync.MeasuredWord(w.ms,it)}else null
                            }
                        }
                        val enriched=LyricSync.enrich(before,measured)
                        if(enriched==null)toast("Нет однозначных совпадений слов в пределах исходных строк")
                        else sheet("Уточнение синхронизации","Совпало строк: "+enriched.lines+" · слов: "+enriched.words+". Слова прежнего текста не заменяются; остальные строки остаются без изменений.",listOf("Сохранить уточнённые тайминги" to {saveCandidate(enriched.raw,tag)}))
                    }
                }
                listOf(previewAction)+if(Lrc.parse(before).isNotEmpty())listOf(enrichAction)else emptyList()
            }
            val compare=if(before.isNotBlank())listOf<Pair<String,()->Unit>>("Прежний текст · оставить без изменений" to {
                val text=Lrc.parse(before).joinToString("\n"){WordLyrics.parse(it).text}.ifBlank{before}
                sheet("Прежний текст",text.take(12000)+(if(text.length>12000)"\n… (предпросмотр сокращён)" else ""),listOf("Оставить прежний текст" to {toast("Прежний текст не изменён")}))
            })else emptyList()
            sheet("Результаты распознавания","Сравните с прежним текстом и выберите лучший вариант. Модели могут ошибаться; ничего не заменяется автоматически.",compare+actions)
        }
        val actions=options.mapIndexed{index,spec->
            val tag=if(index==0)"Подходит · " else if(spec.id=="small-q5_1")"Меньше загрузка · " else ""
            (tag+spec.title) to retry@{
                val fresh=memory()
                if(spec !in WhisperModelSpec.musicOptions(currentModel,fresh.availMem,fresh.lowMemory,filesDir.usableSpace)){
                    toast("Свободная память или место изменились");return@retry
                }
                fun run(input:StemEngine.Bundle?){
                    if(!stemBusy&&unchanged()){
                        stemWork("Whisper "+spec.id+"…",{WhisperLocal.transcribeQuality(this,Uri.parse(original.uri),input,spec,language){updateWork(it)}}){raw->
                            preview(listOf((if(input==null)"Оригинальный микс" else "Выделенный вокал")+" · "+spec.id to raw))
                        }
                    }else toast("Состояние изменилось; повторите выбор")
                }
                val inputs=mutableListOf<Pair<String,()->Unit>>()
                if(stem!=null){
                    inputs.add("Сравнить оба · одна загрузка модели" to {
                        if(!stemBusy&&unchanged()){
                            stemWork("Whisper · два входа…",{WhisperLocal.transcribeQualityPair(this,Uri.parse(original.uri),stem,spec,language){updateWork(it)}}){pair->
                                preview(listOf("Оригинальный микс" to pair.first,"Выделенный вокал" to pair.second))
                            }
                        }else toast("Состояние изменилось; повторите выбор")
                    })
                    inputs.add("Выделенный вокал · скачать и распознать" to {run(stem)})
                }
                inputs.add("Оригинальный микс · скачать и распознать" to {run(null)})
                sheet(spec.title,spec.russianAdvice+"\nВременная загрузка: "+(spec.size/1000000)+" МБ. Текущая "+currentModel.id+" останется установленной. Сравнивайте входы; результат песни требует проверки.",inputs)
            }
        }
        val local=if(stem==null)emptyList() else listOf<Pair<String,()->Unit>>("Текущая модель · сравнить оба входа офлайн" to {
            if(!stemBusy&&unchanged()){
                stemWork("Whisper · два входа…",{
                    val uri=Uri.parse(original.uri)
                    val mix=WhisperLocal.transcribe(this,uri,null,language){updateWork("Оригинал · "+it)}
                    check(!Thread.currentThread().isInterrupted)
                    val vocals=WhisperLocal.transcribe(this,uri,stem,language){updateWork("Вокал · "+it)}
                    mix to vocals
                }){pair->preview(listOf("Оригинальный микс" to pair.first,"Выделенный вокал" to pair.second))}
            }else toast("Состояние изменилось; повторите выбор")
        })
        sheet("Варианты качества песни","Сравните вокал и оригинальный микс. Временные модели не заменяют установленную. Точность пения пока не подтверждена.",local+actions)
    }
'''
s=s[:start]+helper+s[start:]
p.write_text(s)

# QA41: extend the opt-in retry to songs in either supported language or auto.
# Preserve the old Russian policy and its tests; no model is removed or downgraded.
specFile=src/'WhisperModelSpec.kt'
specText=specFile.read_text()
specAnchor='    val maxBytes get()=models.maxOf{it.size}'
assert specText.count(specAnchor)==1
specText=specText.replace(specAnchor,'''    // Candidate order from speech evidence and resource cost, not a singing claim.
    fun musicOptions(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long):List<Model> {
        if(current !in models)return emptyList()
        val order=listOf("large-v3-q5_0","large-v3-turbo-q5_0","medium-q5_0","small","small-q5_1","base","base-q5_1","tiny")
        val rank=order.indexOf(current.id)
        return russianOrder.mapNotNull{id->models.firstOrNull{it.id==id}}
            .filter{!it.weakRussian&&order.indexOf(it.id)<rank&&fit(it,availableRam,lowMemory,freeStorage,null)==Fit.READY}
    }
'''+specAnchor)
specFile.write_text(specText)
whisperFile=src/'WhisperLocal.kt'
whisperText=whisperFile.read_text()
for old,new in [
 ('spec:WhisperModelSpec.Model,status:(String)->Unit):String{','spec:WhisperModelSpec.Model,language:String="ru",status:(String)->Unit):String{'),
 ('require(current.weakRussian)','require(language in listOf("ru","en","auto"))\n        require(spec in WhisperModelSpec.musicOptions(current,Long.MAX_VALUE,false,Long.MAX_VALUE))'),
 ('return transcribeFile(c,uri,stem,"ru",null,tmp,status)','return transcribeFile(c,uri,stem,language,null,tmp,status)')
]:
    # Scope signature edit to transcribeQuality only (the download method has a different signature).
    assert whisperText.count(old)==1,(old,whisperText.count(old))
    whisperText=whisperText.replace(old,new)
# QA42: reuse one verified download for a two-input comparison, never choose by reference.
qualityStart=whisperText.index('    fun transcribeQuality(')
qualityEnd=whisperText.index('    private fun transcribeFile(',qualityStart)
quality=whisperText[qualityStart:qualityEnd]
signature='    fun transcribeQuality(c:Context,uri:Uri,stem:StemEngine.Bundle?,spec:WhisperModelSpec.Model,language:String="ru",status:(String)->Unit):String{'
assert quality.count(signature)==1
quality=quality.replace(signature,'''    fun transcribeQuality(c:Context,uri:Uri,stem:StemEngine.Bundle?,spec:WhisperModelSpec.Model,language:String="ru",status:(String)->Unit):String =
        withQualityWeights(c,spec,language,status){weights->transcribeFile(c,uri,stem,language,null,weights,status)}
    fun transcribeQualityPair(c:Context,uri:Uri,stem:StemEngine.Bundle,spec:WhisperModelSpec.Model,language:String,status:(String)->Unit):Pair<String,String> =
        withQualityWeights(c,spec,language,status){weights->
            val mix=transcribeFile(c,uri,null,language,null,weights){status("Оригинал · "+it)}
            check(!Thread.currentThread().isInterrupted)
            val vocals=transcribeFile(c,uri,stem,language,null,weights){status("Вокал · "+it)}
            mix to vocals
        }
    private fun <T> withQualityWeights(c:Context,spec:WhisperModelSpec.Model,language:String,status:(String)->Unit,work:(File)->T):T{''')
oldReturn='return transcribeFile(c,uri,stem,language,null,tmp,status)'
assert quality.count(oldReturn)==1
quality=quality.replace(oldReturn,'return work(tmp)')
whisperText=whisperText[:qualityStart]+quality+whisperText[qualityEnd:]
whisperFile.write_text(whisperText)
qaFile=root/'tests/WhisperModel62Test.kt'
qaText=qaFile.read_text()
qaAnchor='    check(WhisperModelSpec.qualityOptions(turbo,Long.MAX_VALUE,false,Long.MAX_VALUE).isEmpty())'
assert qaText.count(qaAnchor)==1
qaText=qaText.replace(qaAnchor,qaAnchor+'''
    check(WhisperModelSpec.musicOptions(base,Long.MAX_VALUE,false,Long.MAX_VALUE).size==5)
    check(WhisperModelSpec.musicOptions(turbo,Long.MAX_VALUE,false,Long.MAX_VALUE).map{it.id}==listOf("large-v3-q5_0"))
    check(WhisperModelSpec.musicOptions(models.last(),Long.MAX_VALUE,false,Long.MAX_VALUE).isEmpty())
    check(WhisperModelSpec.musicOptions(base,Long.MAX_VALUE,true,Long.MAX_VALUE).isEmpty())
    check(WhisperModelSpec.musicOptions(base,Long.MAX_VALUE,false,0).isEmpty())
    check(WhisperModelSpec.musicOptions(base,2*1024*mib,false,250*mib).map{it.id}==listOf("small-q5_1"))
''')
qaFile.write_text(qaText)
for name in ['LyricsLookup.kt','LyricsMatch.kt','WaveDiskCache.kt','LibrarySearch.kt','LyricSync.kt','AutoLyricAlignment.kt','LyricRequestPlan.kt']:shutil.copyfile(Path(__file__).parent/name,src/name)
core=root/'tests/run-core.sh';coreText=core.read_text();assert coreText.count('TimedLineEdit,LibrarySearch,')==1;core.write_text(coreText.replace('TimedLineEdit,LibrarySearch,','TimedLineEdit,LibrarySearch,LyricsMatch,'))
styles=res/'values/styles.xml';xml=styles.read_text()
assert '</style></resources>' in xml
xml=xml.replace('</style></resources>','<item name="android:alertDialogTheme">@style/RemixAlert</item></style><style name="RemixAlert" parent="android:style/Theme.Material.Dialog.Alert"><item name="android:fontFamily">sans</item><item name="android:colorAccent">#C0B0FF</item><item name="android:colorBackgroundFloating">#1D202B</item><item name="android:textColorPrimary">#F5F3FA</item><item name="android:textColorSecondary">#BCB8CB</item><item name="android:windowBackground">@drawable/remix_dialog_bg</item></style></resources>')
styles.write_text(xml)
(res/'drawable/remix_dialog_bg.xml').write_text('<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle"><solid android:color="#1D202B"/><corners android:radius="20dp"/><padding android:left="12dp" android:top="8dp" android:right="12dp" android:bottom="8dp"/></shape>')
print("PASS: drawer, optional categories, manual lyric search, model sheet and dark dialog theme")
