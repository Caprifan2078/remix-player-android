from pathlib import Path
import sys
root=Path(sys.argv[1]); src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text(); assert s.count(a)==1,(str(p),a[:100],s.count(a));p.write_text(s.replace(a,b))
p=src/'WorkGate.kt'
edit(p,'    @Synchronized fun current():Ticket?=active','    @Synchronized fun current():Ticket?=active\n    @Synchronized fun acceptsProgress(t:Ticket):Boolean=active===t&&!t.cancelled')
p=src/'MainActivity.kt'
edit(p,'    private fun cancelWork(){workTicket?.let{workGate.cancel(it);stemStatus="Отмена…"}}','''    private fun cancelWork(){workGate.current()?.let{ticket->
        workGate.cancel(ticket);stemStatus="Отмена… завершаем обработку"
        setTextChanged(globalWorkText,stemStatus);setTextChanged(backupStatus,stemStatus);setTextChanged(studioStatusView,stemStatus)
    }}''')
edit(p,'                setTextChanged(globalWorkText,stemStatus)','''                if(workGate.current()?.cancelled==true)stemStatus="Отмена… завершаем обработку"
                setTextChanged(globalWorkText,stemStatus)
                setTextChanged(backupStatus,stemStatus);setTextChanged(studioStatusView,stemStatus)''')
edit(p,'    private fun updateWork(message:String){runOnUiThread{if(!isDestroyed){stemStatus=message;backupStatus?.text=message;studioStatusView?.text=message}}}', '''    private fun updateWork(message:String){
        val ticket=workGate.current()?:return
        runOnUiThread{if(!isDestroyed&&workGate.acceptsProgress(ticket)){stemStatus=message;backupStatus?.text=message;studioStatusView?.text=message}}
    }''')
edit(p,'if(!isDestroyed){stemStatus=msg;if(screen=="Текст")render()}','if(!isDestroyed&&workGate.current()?.cancelled==false){stemStatus=msg;if(screen=="Текст")render()}')
edit(p,'if(!isDestroyed){stemStatus="${preset.name}: $progress%";studioStatusView?.text=stemStatus}','if(!isDestroyed&&workGate.current()?.cancelled==false){stemStatus="${preset.name}: $progress%";studioStatusView?.text=stemStatus}')
edit(p,'    private fun openSearchPage(url:String){\n        runCatching{startActivity(Intent(Intent.ACTION_VIEW,Uri.parse(url)))}.onFailure{toast("Не найден браузер")}\n    }','''    private fun openSearchPage(url:String){
        val uri=Uri.parse(url)
        if(uri.scheme!="https"||uri.host.isNullOrBlank()){toast("Некорректная ссылка");return}
        val intent=Intent(Intent.ACTION_VIEW,uri).addCategory(Intent.CATEGORY_BROWSABLE)
        if(runCatching{startActivity(intent)}.isSuccess)return
        if(runCatching{startActivity(Intent.createChooser(intent,"Открыть в браузере"))}.isSuccess)return
        sheet("Не удалось открыть браузер",url,listOf("Копировать ссылку" to {
            (getSystemService(CLIPBOARD_SERVICE) as android.content.ClipboardManager).setPrimaryClip(android.content.ClipData.newPlainText("Поиск текста",url));toast("Ссылка скопирована")
        }))
    }''')
# Browser providers remain available after failures and successful result lists.
edit(p,'        fun search(){\n            if(!dialog.isShowing)return','''        fun google(input:String)=Uri.parse("https://www.google.com/search").buildUpon().appendQueryParameter("q",input.trim()+" lyrics").build().toString()
        fun browserOptions(input:String){
            results.addView(btn("Google · в браузере"){openSearchPage(google(input))})
            results.addView(btn("Яндекс · в браузере"){openSearchPage(FragmentSearch.url(input,yandex=true))})
            results.addView(btn("Копировать фразу"){(getSystemService(CLIPBOARD_SERVICE) as android.content.ClipboardManager).setPrimaryClip(android.content.ClipData.newPlainText("Слова песни",input));toast("Фраза скопирована")})
        }
        fun search(){
            if(!dialog.isShowing)return''')
edit(p,'            results.addView(btn("Открыть этот запрос в браузере"){openSearchPage(url)})\n            results.addView(btn("Искать эту фразу в Яндексе"){openSearchPage(FragmentSearch.url(input,yandex=true))})','            browserOptions(input)')
a='''                    if(hits.isEmpty()){
                        results.addView(btn("Искать эту фразу в Яндексе"){openSearchPage(FragmentSearch.url(input,yandex=true))})
                        results.addView(btn("Открыть этот запрос в браузере"){openSearchPage(url)})
                    }else results.addView(btn("Другие варианты поиска…"){
                        sheet("Открыть в браузере",actions=listOf(
                            "Brave Search" to {openSearchPage(url)},
                            "Яндекс" to {openSearchPage(FragmentSearch.url(input,yandex=true))}
                        ))
                    })'''
edit(p,a,'                    browserOptions(input)')
edit(p,'"Brave временно ограничил запросы. Откройте ту же фразу в Яндексе или повторите позже."','"Brave временно ограничил запросы. Google и Яндекс доступны ниже; можно скопировать фразу."')
# A manual search must not be queued behind audio IO; cancel immediately, suppress stale completion.
edit(p,'    private fun startLyricSearch(t:Track,title:String,artist:String){','''    private val manualLyricSearchIo=FragmentRequestQueue()
    private var manualLyricGeneration=0L
    private fun startLyricSearch(t:Track,title:String,artist:String){''')
edit(p,'        loading.setOnDismissListener{cancelled.set(true)}','''        val request=++manualLyricGeneration
        loading.setOnDismissListener{
            cancelled.set(true)
            if(manualLyricGeneration==request){manualLyricGeneration++;manualLyricSearchIo.cancel();lyricsBusy=false}
        }''')
edit(p,'        io.execute{\n            val result=runCatching{LyricsLookup.searchDetailed(title,artist,expectedSeconds){cancelled.get()}}\n            runOnUiThread{\n                if(!isDestroyed){','''        manualLyricSearchIo.replace {
            val result=runCatching{LyricsLookup.searchDetailed(title,artist,expectedSeconds){cancelled.get()}}
            runOnUiThread{
                if(isDestroyed||manualLyricGeneration!=request||cancelled.get())return@runOnUiThread
                if(!isFinishing){''')
s=p.read_text();a=s.index('                            if(rows.isEmpty())lyricFallback(t,rev,title,artist,found.incomplete)');b=s.index('\n                        }.onFailure{sheet("Поиск недоступен"',a)
s=s[:a]+'''                            if(rows.isEmpty())lyricFallback(t,rev,title,artist,found.incomplete)
                            else showLyricSearchResults(t,rev,title,artist,rows,found.incomplete)'''+s[b:];p.write_text(s)
edit(p,'"Повторить поиск" to {startLyricSearch(t,title,artist)},"Распознать аудио на телефоне"','"Повторить поиск" to {startLyricSearch(t,title,artist)},"Поиск в интернете" to {webSongSearch(title,artist,true)},"Распознать аудио на телефоне"')
edit(p,'override fun onDestroy(){cancelLibrarySearch();','override fun onDestroy(){manualLyricGeneration++;manualLyricSearchIo.close();cancelLibrarySearch();')
edit(p,'missingCovers.evictAll();cancelWork();stemIo.shutdown();super.onDestroy()','missingCovers.evictAll();workTicket?.let{workGate.cancel(it)};stemIo.shutdown();super.onDestroy()')
# Translation is an explicitly reviewed draft, not an automatic overwrite.
edit(p,'        stemWork("Перевод текста · подготовка",{','        val previous=translated(t,raw)\n        stemWork("Перевод текста · подготовка",{')
edit(p,'            getSharedPreferences("translations",MODE_PRIVATE).edit().putString(translationKey(t,raw),JSONArray(lines).toString()).apply()\n            toast("Перевод сохранён")','            reviewTranslation(t,raw,lines,previous)')
edit(p,'    private fun editSavedTranslation(t:Track,raw:String,rows:List<String>){','''    private fun editSavedTranslation(t:Track,raw:String,rows:List<String>)=reviewTranslation(t,raw,rows,rows)
    private fun reviewTranslation(t:Track,raw:String,rows:List<String>,previous:List<String>){''')
edit(p,'.setTitle("Исправить перевод").setMessage("Сохраните порядок строк. У каждой строки оригинала останется прежнее время.")',''' .setTitle("Проверить перевод").setMessage("Это машинный черновик, не литературный перевод. Проверьте сленг и смысл. Сохраните порядок строк.\\n\\n"+PortableSettings.translationInput(raw).zip(rows).take(4).joinToString("\\n\\n"){(a,b)->"$a\\n→ $b"}.take(1200))''')
edit(p,'if(libraryIndex.get(t.uri)?.let{rawLyrics(it)}!=raw||translated(t,raw)!=rows){','if(libraryIndex.get(t.uri)?.let{rawLyrics(it)}!=raw||translated(t,raw)!=previous){')
edit(p,'            getSharedPreferences("translations",MODE_PRIVATE).edit().putString(translationKey(t,raw),JSONArray(edited).toString()).apply()\n            dialog.dismiss();render()','''            if(!getSharedPreferences("translations",MODE_PRIVATE).edit().putString(translationKey(t,raw),JSONArray(edited).toString()).commit()){field.error="Не удалось сохранить перевод";return@setOnClickListener}
            dialog.dismiss();render()''')
edit(p,'Языковые модели занимают около 30 МБ каждая. Текст остаётся на устройстве.','ML Kit: локальный машинный черновик, может ошибаться на песнях и сленге. Модели около 30 МБ; текст остаётся на устройстве. Перед сохранением будет проверка.')
# Native abort callback is checked during whisper.cpp inference, not only between windows.
p=root/'native/whisper/bridge.cpp'
if p.exists():
    edit(p,'// Group byte-level tokens','''// The Java worker can be interrupted while whisper_full is executing. The
// callback may run on a GGML worker: use its own JNIEnv and a global Thread ref.
struct AbortState { JavaVM* vm; jobject worker; jmethodID interrupted; };
static bool abort_whisper(void* data){
    auto* a=static_cast<AbortState*>(data);JNIEnv* env=nullptr;
    const jint state=a->vm->GetEnv(reinterpret_cast<void**>(&env),JNI_VERSION_1_6);
    bool attached=false;
    if(state==JNI_EDETACHED){
        if(a->vm->functions->AttachCurrentThread(a->vm,reinterpret_cast<void**>(&env),nullptr)!=JNI_OK)return true;
        attached=true;
    }else if(state!=JNI_OK)return true;
    const bool stop=env->CallBooleanMethod(a->worker,a->interrupted)==JNI_TRUE;
    const bool failed=env->ExceptionCheck();
    if(failed&&attached)env->ExceptionClear();
    if(attached)a->vm->DetachCurrentThread();
    return stop||failed;
}
// Group byte-level tokens''')
    edit(p,'    int rc=whisper_full(ctx,p,data.data(),n);e->ReleaseStringUTFChars(language,lang);if(rc!=0)return nullptr;','''    JavaVM* vm=nullptr;
    jclass thread=e->FindClass("java/lang/Thread");
    if(!thread||e->GetJavaVM(&vm)!=JNI_OK){e->ReleaseStringUTFChars(language,lang);return nullptr;}
    auto current=e->GetStaticMethodID(thread,"currentThread","()Ljava/lang/Thread;");
    auto interrupted=e->GetMethodID(thread,"isInterrupted","()Z");
    if(!current||!interrupted){e->ReleaseStringUTFChars(language,lang);return nullptr;}
    jobject local=e->CallStaticObjectMethod(thread,current);
    if(!local||e->ExceptionCheck()){e->ReleaseStringUTFChars(language,lang);return nullptr;}
    jobject worker=e->NewGlobalRef(local);e->DeleteLocalRef(local);
    if(!worker){e->ReleaseStringUTFChars(language,lang);return nullptr;}
    AbortState abort{vm,worker,interrupted};p.abort_callback=abort_whisper;p.abort_callback_user_data=&abort;
    const int rc=abort_whisper(&abort)?-1:whisper_full(ctx,p,data.data(),n);
    const bool cancelled=abort_whisper(&abort);e->DeleteGlobalRef(worker);e->ReleaseStringUTFChars(language,lang);
    if(rc!=0||cancelled)return nullptr;''')
p=src/'WhisperLocal.kt'
edit(p,'val h=open(tmp.absolutePath);','check(!Thread.currentThread().isInterrupted);val h=open(tmp.absolutePath);')
edit(p,'handle=open(weights.absolutePath);','check(!Thread.currentThread().isInterrupted);handle=open(weights.absolutePath);')
edit(p,'?:error("Ошибка инференса Whisper");check(!Thread.currentThread().isInterrupted);WhisperSegments.parse(out.toString(Charsets.UTF_8),offset,ms,omitSoundCues=true)',';if(Thread.currentThread().isInterrupted)throw InterruptedException("Whisper отменён");WhisperSegments.parse((out?:error("Ошибка инференса Whisper")).toString(Charsets.UTF_8),offset,ms,omitSoundCues=true)')
# Give the user a meaningful status before entering the potentially long native call.
edit(p,'val segments=if(prepared!=null){val out=recognize','val segments=if(prepared!=null){status(WorkProgress.transcription(spec.id,offset,totalMs)+" · обработка фрагмента");val out=recognize')
print('PASS: cancellation, manual search and translation review patch applied')
