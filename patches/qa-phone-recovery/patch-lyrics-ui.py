#!/usr/bin/env python3
"""Keep catalogue search and recognition separate; reduce repetitive empty-screen controls."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);p=root/'app/src/main/java/app/remix/player/MainActivity.kt'
def edit(a,b):
    s=p.read_text();assert s.count(a)==1,(a[:120],s.count(a));p.write_text(s.replace(a,b))
edit('''        saveLyricTiming(live,revision,"",words)
        handler.post{
            val target=libraryIndex.get(live.uri)
            if(target!=null&&target.lyrics==words&&uiStarted&&screen=="Текст"&&lyricSearchCurrent(target,lyricRevision(target)))autoSyncKnownLyrics(target)
        }''','''        // This action promises words, not recognition or a model download.
        saveLyricTiming(live,revision,"",words)''')
edit('''                            else if(explicit)afterRender={
                                val live=libraryIndex.get(targetId)
                                if(live!=null&&live.lyrics==words&&uiStarted&&screen=="Текст"&&lyricSearchCurrent(live,lyricRevision(live)))autoSyncKnownLyrics(live)
                            }''','''                            else if(explicit)toast("Текст найден. Синхронизация — по желанию.")''')
edit('''                                        val live=libraryIndex.get(t.uri)
                                        if(live!=null&&live.lyrics==words&&lyricSearchCurrent(live,lyricRevision(live)))autoSyncKnownLyrics(live)''','''                                        // Keep found words. The visible synchronization action is explicit.''')
edit('''        if(!incomplete&&rawLyrics(t).isBlank()&&!MixerSession.active&&lyricSearchTargetMs()>0){
            recognizeMissingLyrics(t,revision);return
        }
        sheet(if(incomplete)"Поиск не завершён" else "Синхронный текст не найден",
            "Проверены название, исполнитель и варианты записи. Можно получить черновик субтитров непосредственно из этого аудиофайла; текст не будет придуман по названию.",
            listOf("Распознать аудио на телефоне" to {recognizeMissingLyrics(t,revision)},
                "Поиск текста в интернете" to {val q=LyricsMatch.discoveryQuery(LyricsMatch.query(title,artist));webSongSearch(q.title,q.artist,true)},
                "Повторить поиск" to {startLyricSearch(t,title,artist)},
                "Изменить запрос" to {manualLyricsSearch(t)}))''','''        sheet(if(incomplete)"Поиск не завершён" else "Текст не найден",
            "Попробуйте уточнить название или вставить готовый текст. Распознавание аудио — отдельное действие.",
            listOf("Изменить запрос" to {manualLyricsSearch(t)},
                "Вставить текст" to {editLyrics(t)},
                "Импортировать файл" to {importLyricFile(t)},
                "Распознать аудио на телефоне" to {recognizeMissingLyrics(t,revision)},
                "Поиск текста в интернете" to {val q=LyricsMatch.discoveryQuery(LyricsMatch.query(title,artist));webSongSearch(q.title,q.artist,true)},
                "Повторить поиск" to {startLyricSearch(t,title,artist)}))''')
edit('''else->"Добавить субтитры"}){findLyricsForTrack(t)}''','''else->"Найти текст песни"}){findLyricsForTrack(t)}''')
edit('''->"Готовим субтитры…";lyricsBusy''','''->"Ищем текст песни…";lyricsBusy''')
edit('''            body.addView(btn("Вставить текст / LRC"){editLyrics(t)})
            body.addView(btn("Импортировать файл"){importLyricFile(t)});body.addView(btn("Модели распознавания · скачать / настроить"){whisperModelDialog()}.apply{isEnabled=!stemBusy})''','''            val inputActions=row()
            inputActions.addView(btn("Вставить текст"){editLyrics(t)}.apply{background=rounded(Color.TRANSPARENT,12)},weight())
            inputActions.addView(btn("Импортировать"){importLyricFile(t)}.apply{background=rounded(Color.TRANSPARENT,12)},weight())
            body.addView(inputActions)''')
edit('''if(raw.isBlank())"Добавьте текст песни (LRC или TXT)." else "Слова сохранены. Для подсветки нажмите автоматическую синхронизацию."''','''if(raw.isBlank())"LRC или TXT · текст сохраняется на устройстве." else "Текст сохранён. Синхронизация по желанию."''')
# Keep all catalogue entries accessible; show a concise initial section and one warning.
edit('''rows:List<LyricsLookup.Result>,incomplete:Boolean=false){
        if(!lyricSearchCurrent(t,revision))return''','''rows:List<LyricsLookup.Result>,incomplete:Boolean=false,expanded:Boolean=false){
        if(!lyricSearchCurrent(t,revision))return''')
edit('''        for(i in order){
            val r=rows[i];val identity=LyricsMatch.timingIdentity(query,candidates[i]);val advice=LyricsMatch.candidateTimingAdvice(query,candidates[i],ms,known)''','''        val confirmed=order.filter{LyricsMatch.timingIdentity(query,candidates[it])}
        val uncertain=order.filterNot{it in confirmed}
        val visible=if(expanded)confirmed+uncertain else (if(confirmed.isEmpty())uncertain.take(3) else confirmed.take(5))
        panel.addView(btn("Изменить запрос"){dialog.dismiss();manualLyricsSearch(t)}.apply{background=rounded(Color.TRANSPARENT,12)})
        if(confirmed.isEmpty())panel.addView(label("Исполнитель не подтверждён. Проверьте варианты перед сохранением.",13,muted))
        for(i in visible){
            val r=rows[i];val identity=LyricsMatch.timingIdentity(query,candidates[i]);val advice=LyricsMatch.candidateTimingAdvice(query,candidates[i],ms,known)''')
edit('''previewLyricResult(t,revision,r,query){showLyricSearchResults(t,revision,title,artist,rows,incomplete)}''','''previewLyricResult(t,revision,r,query){showLyricSearchResults(t,revision,title,artist,rows,incomplete,expanded)}''')
edit('''        panel.addView(btn("Распознать мой аудиофайл"){dialog.dismiss();recognizeMissingLyrics(t,revision)})
        panel.addView(btn("Изменить запрос"){dialog.dismiss();manualLyricsSearch(t)})''','''        if(visible.size<order.size)panel.addView(btn("Показать ещё · "+(order.size-visible.size)){dialog.dismiss();showLyricSearchResults(t,revision,title,artist,rows,incomplete,true)})
        panel.addView(btn("Распознать мой аудиофайл"){dialog.dismiss();recognizeMissingLyrics(t,revision)})''')
# A blank lyrics fixture with network auto-search disabled has a single primary action.
p=root/'app/src/androidTest/java/app/remix/player/MixerLyricsUiAcceptanceTest.kt'
edit('''    @Test fun plainLyricsExposeOneTapAutomaticSync(){''','''    @Test fun emptyLyricsKeepsCatalogueAndOptionalToolsSeparate(){
        val prefs=c.getSharedPreferences("play_options",0);val had=prefs.contains("auto_lyrics");val prior=prefs.getBoolean("auto_lyrics",true)
        try{
            check(prefs.edit().putBoolean("auto_lyrics",false).commit())
            fixture(customLyrics=""){p->
                click("Текст")
                await("Primary catalogue action missing"){button("Найти текст песни")!=null&&button("Вставить текст")!=null&&button("Импортировать")!=null}
                main{
                    assertNull(button("Модели распознавания · скачать / настроить"));assertNull(button("Добавить субтитры"));assertFalse(p.playWhenReady)
                    val insert=button("Вставить текст")!!;val imported=button("Импортировать")!!
                    assertSame(insert.parent,imported.parent);assertTrue(insert.height>=48*c.resources.displayMetrics.density-1);assertTrue(imported.height>=48*c.resources.displayMetrics.density-1)
                    assertTrue(views(activity()!!.window.decorView).any{it.isShown&&it.contentDescription=="Инструменты текста"})
                }
                capture("lyrics-empty-simplified")
            }
        }finally{prefs.edit().apply{if(had)putBoolean("auto_lyrics",prior)else remove("auto_lyrics")}.commit()}
    }
    @Test fun plainLyricsExposeOneTapAutomaticSync(){''')
print('PASS: catalogue-only search, compact empty lyrics, bounded initial result presentation, UI fixture')
