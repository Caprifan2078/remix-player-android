from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';p=src/'MainActivity.kt'
s=p.read_text()
old='''            listOf("Искать в интернете · в приложении" to {'''
new='''            listOf("Другой источник текста · lyrics.ovh" to {askExtraLyrics(t,revision,title,artist)},"Искать в интернете · в приложении" to {'''
assert s.count(old)==1;s=s.replace(old,new)
old='listOf("Повторить поиск" to {startLyricSearch(t,title,artist)},"Поиск в приложении"'
new='listOf("Повторить поиск" to {startLyricSearch(t,title,artist)},"Другой источник текста · lyrics.ovh" to {askExtraLyrics(t,rev,title,artist)},"Поиск в приложении"'
assert s.count(old)==1;s=s.replace(old,new)
old='}.onFailure{sheet("Поиск недоступен","Проверьте подключение к интернету и повторите запрос.",listOf('
new='}.onFailure{error->sheet("Поиск недоступен",if(error is LyricRequestPlan.HttpFailure&&error.status==429)"Каталог временно ограничил запросы. Подождите и повторите поиск либо выберите другой источник." else "Проверьте подключение к интернету и повторите запрос.",listOf('
assert s.count(old)==1;s=s.replace(old,new)
old='        panel.addView(btn("Изменить запрос"){dialog.dismiss();manualLyricsSearch(t)}.apply{background=rounded(Color.TRANSPARENT,12)})'
new='''        panel.addView(btn("Другой источник текста · lyrics.ovh"){dialog.dismiss();askExtraLyrics(t,revision,title,artist)})
        panel.addView(btn("Изменить запрос"){dialog.dismiss();manualLyricsSearch(t)}.apply{background=rounded(Color.TRANSPARENT,12)})'''
assert s.count(old)==1;s=s.replace(old,new)
anchor='    private fun canRecognizeMissingLyrics(t:Track,revision:Any?)='
assert s.count(anchor)==1
method='''    private fun askExtraLyrics(t:Track,revision:Any?,title:String,artist:String){
        if(!lyricSearchCurrent(t,revision)||stemBusy||lyricsBusy)return
        val q=LyricsMatch.discoveryQuery(LyricsMatch.discoveryOriginal(LyricsMatch.query(title,artist)))
        if(q.title.isBlank()||q.artist.isBlank()){toast("Укажите название и исполнителя");manualLyricsSearch(t);return}
        android.app.AlertDialog.Builder(this,R.style.RemixAlert).setTitle("Другой источник текста")
            .setMessage("Сервис lyrics.ovh получит название и исполнителя; аудиофайл не отправляется. Он вернёт только слова без проверенных таймингов. Перед сохранением проверьте песню.")
            .setNegativeButton("Отмена",null).setPositiveButton("Искать"){_,_->startExtraLyrics(t,revision,q)}.show()
    }
    private fun startExtraLyrics(t:Track,revision:Any?,q:LyricsMatch.Query){
        if(!lyricSearchCurrent(t,revision)||stemBusy||lyricsBusy||MixerSession.active)return
        val cancelled=java.util.concurrent.atomic.AtomicBoolean(false);val request=++manualLyricGeneration
        lyricsBusy=true
        val loading=android.app.Dialog(this)
        loading.setOnDismissListener{cancelled.set(true);if(manualLyricGeneration==request){manualLyricGeneration++;manualLyricSearchIo.cancel();lyricsBusy=false}}
        val panel=lyricSearchPanel();val header=row()
        header.addView(label("Ищем слова · lyrics.ovh",20,Color.WHITE,true),weight())
        header.addView(iconButton(R.drawable.remix_close,"Отменить поиск"){loading.dismiss()});panel.addView(header)
        panel.addView(label(q.artist+" · "+q.title,15,muted));showLyricPanel(loading,panel)
        manualLyricSearchIo.replace {
            val alternative=LyricsMatch.variants(q).asReversed().firstOrNull{LyricsMatch.key(it.title)!=LyricsMatch.key(q.title)}
            val candidates=listOfNotNull(q,alternative).map{it.artist to it.title}
            val result=runCatching{ExtraLyrics.lookupFirst(candidates)}
            runOnUiThread{
                if(isDestroyed||isFinishing||manualLyricGeneration!=request||cancelled.get())return@runOnUiThread
                lyricsBusy=false;val visible=loading.isShowing;loading.dismiss()
                if(visible&&uiStarted&&screen=="Текст"&&lyricSearchCurrent(t,revision)){
                    result.onSuccess{raw->
                        if(raw.isNullOrBlank())sheet("Текст не найден","Другой источник не вернул слова. Попробуйте изменить запрос.",listOf("Изменить запрос" to {manualLyricsSearch(t)}))
                        else previewLyricResult(t,revision,LyricsLookup.Result(q.title,"",0,null,raw),q){lyricFallback(t,revision,q.title,q.artist,false)}
                    }.onFailure{sheet("Источник недоступен","Проверьте соединение и попробуйте позже.",listOf("Изменить запрос" to {manualLyricsSearch(t)}))}
                }
            }
        }
    }
'''
s=s.replace(anchor,method+anchor);p.write_text(s)
shutil.copyfile(Path(__file__).with_name('ExtraLyrics.kt'),src/'ExtraLyrics.kt')
androidTests=root/'app/src/androidTest/java/app/remix/player';androidTests.mkdir(parents=True,exist_ok=True)
shutil.copyfile(Path(__file__).with_name('ExtraLyricsAndroidTest.kt'),androidTests/'ExtraLyricsAndroidTest.kt')
print('PASS: explicit alternate plain-lyrics source with confirmation')
