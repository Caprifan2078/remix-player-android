#!/usr/bin/env python3
"""Continuous, recycled library rows and independently useful online discovery."""
from pathlib import Path
import sys, shutil
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';p=src/'MainActivity.kt'
s=p.read_text()
def replace(a,b):
    global s
    assert s.count(a)==1,(a[:120],s.count(a))
    s=s.replace(a,b)
def section(a,b,new):
    global s
    start=s.index(a);end=s.index(b,start)
    s=s[:start]+new+s[end:]

# Keep the existing private ScrollView for every other screen. The library uses a
# separate native list in the same weighted root slot, never a nested ScrollView.
replace('private fun render(){','private fun render(){restoreLibraryPane();')
replace('sortMode=saved.getInt("sortMode",0).coerceIn(0,2)','sortMode=saved.getInt("sortMode",0).coerceIn(0,4)')
replace('1->songs.sortedBy{it.title.lowercase()};2->songs.sortedWith(compareBy({it.artist.lowercase()},{it.title.lowercase()}));else->','1->songs.sortedWith(compareBy({it.title.lowercase(java.util.Locale.ROOT)},{it.artist.lowercase(java.util.Locale.ROOT)}));2->songs.sortedWith(compareBy({it.artist.lowercase(java.util.Locale.ROOT)},{it.title.lowercase(java.util.Locale.ROOT)}));3->songs.asReversed();4->songs.sortedWith(compareByDescending<Track>{it.title.lowercase(java.util.Locale.ROOT)}.thenBy{it.artist.lowercase(java.util.Locale.ROOT)});else->')
replace('"Сортировка: "+listOf(if(selectedPlaylist==null)"По добавлению" else "Порядок плейлиста","По названию","По исполнителю")[sortMode] to {sortMode=(sortMode+1)%3;shownSongs=100;render()},','"Сортировка: "+librarySortNames()[sortMode] to {librarySortDialog()},')
section('    private fun library(){','    /** Snapshot the visible filtered list',r'''    private var libraryPane:LinearLayout?=null
    private var libraryList:android.widget.ListView?=null
    private var libraryPosition=0
    private var libraryOffset=0
    private var libraryKey=""
    private var libraryPlaybackRefresh:(()->Unit)?=null
    private fun restoreLibraryPane(){
        val pane=libraryPane?:return
        libraryList?.let{list->libraryPosition=list.firstVisiblePosition;libraryOffset=list.getChildAt(0)?.top?:0}
        (pane.parent as? ViewGroup)?.removeView(pane)
        libraryPane=null;libraryList=null;libraryPlaybackRefresh=null
        mainScroll.visibility=View.VISIBLE
    }
    private fun librarySortNames()=listOf(if(selectedPlaylist==null)"Сначала добавленные" else "Порядок плейлиста","Название: А–Я / A–Z","Исполнитель: А–Я / A–Z","Последние добавленные","Название: Я–А / Z–A")
    private fun librarySortDialog(){
        val choices=librarySortNames()
        android.app.AlertDialog.Builder(this).setTitle("Сортировка песен").setSingleChoiceItems(choices.toTypedArray(),sortMode){d,i->
            d.dismiss();sortMode=i;libraryKey="";render()
        }.setNegativeButton("Отмена",null).show()
    }
    private fun library(){
        val pane=column();val slot=root.indexOfChild(mainScroll)
        check(slot>=0)
        mainScroll.visibility=View.GONE
        root.addView(pane,slot,LinearLayout.LayoutParams(-1,0,1f))
        libraryPane=pane
        pane.addView(label("Моя музыка",20,Color.WHITE,true))
        val searchRow=row()
        val search=EditText(this).apply{hint="Поиск музыки";contentDescription="Поиск по песне, исполнителю, альбому или ремиксу";setSingleLine();setText(query)}
        searchRow.addView(search,weight());searchRow.addView(iconButton(R.drawable.remix_filter,"Фильтры и инструменты"){libraryMenu()});pane.addView(searchRow)
        val filters=row()
        val count=label("",13,muted)
        filters.addView(count,weight())
        filters.addView(btn("Сортировка"){librarySortDialog()}.apply{background=rounded(Color.TRANSPARENT,12);setSingleLine();contentDescription="Сортировка: "+librarySortNames()[sortMode]})
        filters.addView(iconButton(if(onlyFavorites)R.drawable.remix_heart_on else R.drawable.remix_heart,"Фильтр избранного"){onlyFavorites=!onlyFavorites;libraryKey="";render()})
        pane.addView(filters)
        if(tracks.isEmpty())pane.addView(btn(if(scanBusy)"Сканирование…" else "Найти музыку на телефоне"){requestScan()})
        if(stemBusy)pane.addView(label(stemStatus,13,accent))
        val empty=column()
        val emptyLabel=label("",14,muted)
        empty.addView(emptyLabel)
        val reset=btn("Сбросить поиск и фильтры"){query="";onlyFavorites=false;selectedPlaylist=null;category=null;categoryMode=0;libraryKey="";render()}
        empty.addView(reset);pane.addView(empty)
        val list=android.widget.ListView(this).apply{
            id=View.generateViewId()
            contentDescription="Список песен"
            divider=null;dividerHeight=dp(6)
            isVerticalScrollBarEnabled=true
            isFastScrollEnabled=false
            isVerticalScrollBarEnabled=false
            isFastScrollAlwaysVisible=false
            cacheColorHint=Color.TRANSPARENT
            setItemsCanFocus(true)
            setPadding(0,0,0,dp(6));clipToPadding=false
        }
        pane.addView(list,LinearLayout.LayoutParams(-1,0,1f));libraryList=list
        list.emptyView=empty
        data class Row(val root:LinearLayout,val title:TextView,val artist:TextView,val match:TextView,val names:LinearLayout,val favorite:android.widget.ImageButton,val more:android.widget.ImageButton,val indicator:ImageView)
        var songs=listOf<Track>();var matches=emptyMap<String,LibrarySearch.Match<Track>>()
        lateinit var fill:()->Unit
        fun playbackRow(h:Row,t:Track){
            val active=current()?.let{it.uri==t.uri||it.group==t.uri}==true
            h.root.background=rounded(if(active)0xff302842.toInt() else Color.TRANSPARENT,12)
            h.title.setTextColor(if(active)accent else Color.WHITE)
            h.indicator.setImageResource(if(active&&controller?.isPlaying==true)R.drawable.remix_playing else R.drawable.remix_music)
            h.indicator.setColorFilter(if(active)accent else muted)
            h.indicator.contentDescription=if(active)if(controller?.isPlaying==true)"Сейчас играет" else "Текущая песня" else null
            h.root.isActivated=active
        }
        val adapter=object:android.widget.BaseAdapter(){
            override fun getCount()=songs.size
            override fun getItem(position:Int)=songs[position]
            override fun getItemId(position:Int)=position.toLong()
            override fun getView(position:Int,convertView:View?,parent:ViewGroup):View{
                val h=convertView?.tag as? Row?:run{
                    val r=row();r.background=rounded(Color.TRANSPARENT,12);r.gravity=Gravity.CENTER_VERTICAL;r.minimumHeight=dp(64);r.setPadding(dp(6),dp(4),dp(2),dp(4))
                    val indicator=ImageView(this@MainActivity).apply{scaleType=ImageView.ScaleType.CENTER_INSIDE;setPadding(dp(7),dp(7),dp(7),dp(7));layoutParams=LinearLayout.LayoutParams(dp(36),dp(40))}
                    r.addView(indicator)
                    val names=column();val title=label("",14,Color.WHITE,true).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END;breakStrategy=android.text.Layout.BREAK_STRATEGY_SIMPLE}
                    val artist=label("",12,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END}
                    val match=label("",12,accent).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END}
                    names.addView(title);names.addView(artist);names.addView(match);r.addView(names,weight())
                    fun action(desc:String)=android.widget.ImageButton(this@MainActivity).apply{
                        background=rounded(Color.TRANSPARENT,12);contentDescription=desc;setColorFilter(accent)
                        scaleType=ImageView.ScaleType.CENTER_INSIDE;setPadding(dp(12),dp(12),dp(12),dp(12))
                        layoutParams=LinearLayout.LayoutParams(dp(48),dp(48))
                    }
                    val favorite=action("Избранное");val more=action("Действия с песней")
                    more.setImageResource(R.drawable.remix_more);r.addView(favorite);r.addView(more)
                    Row(r,title,artist,match,names,favorite,more,indicator).also{r.tag=it}
                }
                val t=getItem(position)
                val found=matches[t.uri]?.takeIf{!it.originalMatches}?.versions.orEmpty()
                val display=LyricsMatch.query(t.title,t.artist)
                h.title.text=display.title.ifBlank{t.title}
                val versions=libraryIndex.versions(t.uri).size
                val artist=display.artist.ifBlank{"Исполнитель неизвестен"}
                h.artist.text=if(versions>1)artist+" · "+versions+" версии" else artist
                playbackRow(h,t)
                h.match.visibility=if(found.isEmpty())View.GONE else View.VISIBLE
                h.match.text=if(found.isEmpty())"" else "Совпадения: "+found.take(3).joinToString(" · "){it.title}+(if(found.size>3)" · +"+(found.size-3) else "")
                val playTrack={
                    val live=libraryIndex.get(t.uri)
                    if(live!=null){
                        val options=found.mapNotNull{libraryIndex.get(it.uri)}
                        when(options.size){0->start(pickVersion(live));1->start(options.first());else->android.app.AlertDialog.Builder(this@MainActivity).setTitle("Найденные версии").setItems(options.map{it.title}.toTypedArray()){_,i->libraryIndex.get(options[i].uri)?.let{start(it)}}.setNegativeButton("Отмена",null).show()}
                    }
                    Unit
                }
                h.root.setOnClickListener{playTrack()};h.names.setOnClickListener{playTrack()};h.indicator.setOnClickListener{playTrack()}
                h.favorite.setImageResource(if(t.favorite)R.drawable.remix_heart_on else R.drawable.remix_heart)
                h.favorite.contentDescription=if(t.favorite)"Убрать из избранного" else "В избранное"
                h.favorite.setOnClickListener{libraryIndex.get(t.uri)?.let{live->live.favorite=!live.favorite;save();fill()}}
                h.more.setOnClickListener{libraryIndex.get(t.uri)?.let{songMenu(it)}}
                return h.root
            }
        }
        list.adapter=adapter
        var lastPlayback:Pair<String?,Boolean>?=null
        libraryPlaybackRefresh={
            val state=current()?.uri to (controller?.isPlaying==true)
            if(lastPlayback!=state){
                lastPlayback=state
                for(i in 0 until list.childCount){
                    val h=list.getChildAt(i)?.tag as? Row?:continue
                    val t=songs.getOrNull(list.firstVisiblePosition+i)?:continue
                    playbackRow(h,t)
                }
            }
        }
        fill={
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
        fill()
    }
''')
# Never silently fail when an exact song is missing in the timed-text catalogue.
replace('    private fun manualLyricsSearch(t:Track){',r'''    private fun openSearchPage(url:String){
        runCatching{startActivity(Intent(Intent.ACTION_VIEW,Uri.parse(url)))}.onFailure{toast("Не найден браузер")}
    }
    private fun webSongSearch(title:String,artist:String,lyrics:Boolean){
        val q=listOf(artist.trim(),title.trim(),if(lyrics)"текст песни" else "").filter{it.isNotBlank()}.joinToString(" ").take(420)
        if(q.isBlank())return
        val yandex=Uri.parse("https://yandex.ru/search/").buildUpon().appendQueryParameter("text",q).build().toString()
        val google=Uri.parse("https://www.google.com/search").buildUpon().appendQueryParameter("q",q).build().toString()
        sheet(if(lyrics)"Найти текст в интернете" else "Найти песню в интернете",q+(if(lyrics)"\nОткроется браузер. Найденный текст можно вставить в редактор текста / LRC." else ""),listOf("Яндекс" to {openSearchPage(yandex)},"Google" to {openSearchPage(google)}))
    }
    private fun manualLyricsSearch(t:Track){''')
replace('        showLyricPanel(dialog,panel)\n    }\n    /** Always keep the existing text','        panel.addView(btn("Искать текст в интернете"){val q=title.text.toString().trim();val a=artist.text.toString().trim();if(q.isBlank())title.error="Введите название" else {dialog.dismiss();webSongSearch(q,a,true)}})\n        showLyricPanel(dialog,panel)\n    }\n    /** Always keep the existing text')
replace('if(rows.isEmpty())sheet("Текст не найден","Попробуйте другое название или исполнителя.",listOf("Изменить запрос" to {manualLyricsSearch(t)}))','if(rows.isEmpty())lyricFallback(t,rev,title,artist,found.incomplete)')
replace('"Повторить поиск" to {startLyricSearch(t,title,artist)},"Изменить запрос" to {manualLyricsSearch(t)}','"Повторить поиск" to {startLyricSearch(t,title,artist)},"Распознать аудио на телефоне" to {recognizeMissingLyrics(t,rev)},"Изменить запрос" to {manualLyricsSearch(t)}')
replace('        panel.addView(btn("Изменить запрос"){dialog.dismiss();manualLyricsSearch(t)})','        panel.addView(btn("Распознать мой аудиофайл"){dialog.dismiss();recognizeMissingLyrics(t,revision)})\n        panel.addView(btn("Изменить запрос"){dialog.dismiss();manualLyricsSearch(t)})')
# The online screen searches a broad metadata catalogue independently of Audius.
replace('    private var onlineRows=listOf<AudiusCatalog.Song>()','    private var onlineRows=listOf<AudiusCatalog.Song>()\n    private var onlineRecordings=listOf<RecordingCatalog.Song>()\n    private var recordingStatus=""')
replace('onlineBusy=true;onlineStatus="Поиск…";onlineRows=emptyList();render()','onlineBusy=true;onlineStatus="Поиск…";onlineRows=emptyList();onlineRecordings=emptyList();recordingStatus="";render()')
replace('        io.execute{\n            val result=runCatching{when(kind){"popular"->AudiusCatalog.trending();','        io.execute{\n            if(kind=="search"){\n                val metadata=runCatching{RecordingCatalog.search(term)}\n                runOnUiThread{if(!isDestroyed){metadata.onSuccess{onlineRecordings=it;recordingStatus=if(it.isEmpty())"MusicBrainz: совпадений нет" else ""}.onFailure{recordingStatus="MusicBrainz недоступен"};if(screen=="Загрузки")render()}}\n            }\n            val result=runCatching{when(kind){"popular"->AudiusCatalog.trending();')
replace('        if(onlineStatus.isNotBlank())body.addView(label(onlineStatus,13,muted))','''        if(recordingStatus.isNotBlank())body.addView(label(recordingStatus,13,muted))
        if(onlineRecordings.isNotEmpty()){
            body.addView(label("Найденные песни · MusicBrainz",16,Color.WHITE,true))
            for(song in onlineRecordings){
                body.addView(btn(song.title+" · "+song.artist+(if(song.ms>0)" · "+fmt(song.ms) else "")){
                    sheet(song.title,song.artist+" · сведения о записи. Скачивание не предоставляется этим каталогом.",listOf(
                        "Найти и слушать в интернете" to {webSongSearch(song.title,song.artist,false)},
                        "Найти текст" to {webSongSearch(song.title,song.artist,true)},
                        "Страница записи" to {openSearchPage("https://musicbrainz.org/recording/"+song.id)}
                    ))
                })
            }
        }
        if(onlineQuery.isNotBlank())body.addView(btn("Поиск по всему интернету"){webSongSearch(onlineQuery,"",false)})
        if(onlineStatus.isNotBlank())body.addView(label("Audius: "+onlineStatus,13,muted))''')
p.write_text(s)
shutil.copyfile(Path(__file__).parent/'RecordingCatalog.kt',src/'RecordingCatalog.kt')
print("PASS: native continuous library list, explicit sorting, broad recording search and lyrics web fallback")
