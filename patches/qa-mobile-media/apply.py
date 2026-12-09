from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';base=Path(__file__).parent
shutil.copyfile(base/'MediaFeedbackPolicy.kt',src/'MediaFeedbackPolicy.kt')
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(str(p),a[:120],s.count(a));p.write_text(s.replace(a,b))
p=root/'native/whisper/bridge.cpp'
edit(p,'        if(a->vm->functions->AttachCurrentThread(a->vm,reinterpret_cast<void**>(&env),nullptr)!=JNI_OK)return true;', '''#ifdef __ANDROID__
        if(a->vm->AttachCurrentThread(&env,nullptr)!=JNI_OK)return true;
#else
        if(a->vm->AttachCurrentThread(reinterpret_cast<void**>(&env),nullptr)!=JNI_OK)return true;
#endif''')
p=root/'app/build.gradle.kts'
edit(p,'    implementation("com.google.mlkit:translate:17.0.3")','    implementation("com.google.mlkit:translate:17.0.3")\n    implementation("com.google.mlkit:language-id:17.0.6")')
p=src/'LyricTranslation.kt'
edit(p,'import com.google.mlkit.nl.translate.*','import com.google.mlkit.nl.translate.*\nimport com.google.mlkit.nl.languageid.LanguageIdentification')
edit(p,'''        require(lines.size in 1..2000);require(source!=target)
        val s=TranslateLanguage.fromLanguageTag(source)?:error("Язык не поддерживается")
        val t=TranslateLanguage.fromLanguageTag(target)?:error("Язык не поддерживается")''','''        require(lines.size in 1..2000)
        val detected=if(source=="auto"){
            status("Перевод · определяем язык оригинала")
            val sample=MediaFeedbackPolicy.languageSample(lines)
            require(sample.isNotBlank()){"Недостаточно текста для определения языка"}
            val identifier=LanguageIdentification.getClient()
            try{MediaFeedbackPolicy.languageCode(Tasks.await(identifier.identifyLanguage(sample),15,TimeUnit.SECONDS))
                ?:error("Не удалось уверенно определить язык. Можно выбрать язык вручную.")}
            finally{identifier.close()}
        }else source
        if(Thread.currentThread().isInterrupted)throw InterruptedException()
        require(detected!=target){"Текст уже на выбранном языке"}
        val s=TranslateLanguage.fromLanguageTag(detected)?:error("Определён язык $detected, но локальный перевод его не поддерживает")
        val t=TranslateLanguage.fromLanguageTag(target)?:error("Язык не поддерживается")
        status("Язык: "+(languages[detected]?:detected)+" → "+(languages[target]?:target))''')
p=src/'MainActivity.kt'
s=p.read_text();a=s.index('    private fun chooseTranslation(t:Track,raw:String){');b=s.index('    private fun translateLyrics(',a)
s=s[:a]+'''    private fun chooseTranslation(t:Track,raw:String){
        if(stemBusy)return
        val codes=LyricTranslation.languages.keys.toList()
        fun options(source:String,target:String){
            sheet("Локальный перевод","Язык оригинала: "+(if(source=="auto")"автоопределение" else LyricTranslation.languages[source])+". ML Kit: машинный черновик. Текст остаётся на устройстве; перевод можно проверить перед сохранением.",listOf(
                "Скачать по Wi-Fi и перевести" to {translateLyrics(t,raw,source,target,true,false)},
                "Разрешить мобильную сеть" to {translateLyrics(t,raw,source,target,true,true)},
                "Только уже установленные модели" to {translateLyrics(t,raw,source,target,false,false)}
            ))
        }
        fun target(source:String){sheet("Перевести на…",actions=codes.filter{it!=source}.map{code->LyricTranslation.languages.getValue(code) to {options(source,code)}})}
        sheet("Перевод текста","Автоопределение работает локально, выбор языка оригинала не обязателен.",listOf(
            "Авто → русский" to {options("auto","ru")},
            "Авто → другой язык" to {target("auto")},
            "Указать язык вручную" to {sheet("Язык оригинала",actions=codes.map{code->LyricTranslation.languages.getValue(code) to {target(code)}})}
        ))
    }
'''+s[b:];p.write_text(s)
p=src/'WhisperLocal.kt'
edit(p,'    fun download(c:Context,spec:WhisperModelSpec.Model,progress:(Int)->Unit):String=', '''    /** Store a verified model without opening it or replacing the current model. */
    private fun stagedModel(c:Context,spec:WhisperModelSpec.Model):File {
        require(spec in WhisperModelSpec.models)
        return File(c.filesDir,"whisper-staged-"+spec.id+".bin")
    }
    fun isStaged(c:Context,spec:WhisperModelSpec.Model)=stagedModel(c,spec).let{it.isFile&&it.length()==spec.size}
    fun removeStaged(c:Context,spec:WhisperModelSpec.Model){val file=stagedModel(c,spec);check(!file.exists()||file.delete()){"Не удалось удалить модель"}}
    fun stageDownload(c:Context,spec:WhisperModelSpec.Model,status:(String)->Unit):String {
        require(available){"Whisper не включён в сборку"}
        val target=stagedModel(c,spec)
        if(isStaged(c,spec)&&VerifiedDownload.matches(target,spec.sha))return spec.id
        require(MediaFeedbackPolicy.canStage(spec.size,c.filesDir.usableSpace)){"Недостаточно места для скачивания модели"}
        val tmp=File(c.filesDir,"whisper-download-"+java.util.UUID.randomUUID()+".bin")
        try{
            WhisperDownload.fetchDetailed(spec,tmp){bytes,stage->status(WorkProgress.download(spec.id,bytes,spec.size,stage))}
            check(!Thread.currentThread().isInterrupted)
            // fetchDetailed verifies size and SHA-256. Only verified bytes are published.
            require(tmp.length()==spec.size)
            java.nio.file.Files.move(tmp.toPath(),target.toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE,java.nio.file.StandardCopyOption.REPLACE_EXISTING)
            return spec.id
        }finally{tmp.delete()}
    }
    fun activateStaged(c:Context,spec:WhisperModelSpec.Model):String {
        require(available&&isStaged(c,spec)){"Сначала скачайте модель"}
        checkMemory(c,spec)
        return activate(c,stagedModel(c,spec))
    }
    fun download(c:Context,spec:WhisperModelSpec.Model,progress:(Int)->Unit):String=''')
p=src/'MainActivity.kt';s=p.read_text();a=s.index('    private fun whisperModelDialog(){');b=s.index('    private fun recognizeWhisperQuality(',a)
s=s[:a]+'''    private fun whisperModelDialog(){
        if(stemBusy)return
        if(!WhisperLocal.available){toast("Whisper не включён в сборку");return}
        val am=getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        fun memory()=android.app.ActivityManager.MemoryInfo().also{am.getMemoryInfo(it)}
        val active=WhisperLocal.installed(this);val info=memory();val disk=filesDir.usableSpace
        val recommendation=WhisperModelSpec.recommendRussian(info.availMem,info.lowMemory,disk,active?.id)
        val models=WhisperModelSpec.models.sortedWith(compareBy<WhisperModelSpec.Model>{if(it.id==active?.id)0 else if(WhisperLocal.isStaged(this,it))1 else if(it.id==recommendation?.id)2 else 3}.thenBy{it.size})
        val actions=models.map{spec->
            val prefix=when{spec.id==active?.id->"✓ ";WhisperLocal.isStaged(this,spec)->"Скачана · ";spec.id==recommendation?.id->"Подходит · ";else->""}
            (prefix+spec.title) to {
                val fresh=memory();val current=WhisperLocal.installed(this);val staged=WhisperLocal.isStaged(this,spec)
                val ramReady=!fresh.lowMemory&&fresh.availMem>=spec.minFreeRam
                val diskReady=MediaFeedbackPolicy.canStage(spec.size,filesDir.usableSpace)
                val summary=spec.description+"\\n"+spec.russianAdvice+"\\n"+spec.musicAdvice+"\\n\\n"+"Скачать можно независимо от ОЗУ. Для запуска нужно около "+(spec.minFreeRam/1048576)+" МиБ свободной ОЗУ. Сейчас: "+(fresh.availMem/1048576)+" МиБ. "+(if(ramReady)"ОЗУ достаточно." else "Для активации освободите ОЗУ.")+(if(!diskReady&&!staged)" Недостаточно места для нового файла." else "")
                val choices=mutableListOf<Pair<String,()->Unit>>()
                if(current?.id!=spec.id){
                    if(staged)choices.add("Активировать скачанную модель" to {
                        if(!stemBusy){
                            val latest=memory()
                            if(latest.lowMemory||latest.availMem<spec.minFreeRam)toast("Модель сохранена. Пока недостаточно свободной ОЗУ для запуска.")
                            else stemWork("Whisper · проверка и активация",{WhisperLocal.activateStaged(this,spec)}){id->toast("Whisper $id активирован");render()}
                        }
                    })
                    else if(diskReady)choices.add("Скачать модель" to {
                        if(!stemBusy)stemWork("Whisper · загрузка",{WhisperLocal.stageDownload(this,spec){updateWork(it)}}){id->toast("Whisper $id скачан. Активируйте его в списке моделей.");handler.post{if(!isDestroyed)whisperModelDialog()}}
                    })
                }
                if(staged)choices.add("Удалить скачанный файл" to {if(!stemBusy)stemWork("Удаление модели…",{WhisperLocal.removeStaged(this,spec)}){toast("Скачанный файл удалён")}})
                choices.add("К списку моделей" to {whisperModelDialog()})
                sheet(spec.title,summary,choices)
            }
        }
        val summary="Активна: "+(active?.title?:"нет")+"\\nСвободно ОЗУ: "+(info.availMem/1048576)+" МиБ · место: "+(disk/1048576)+" МиБ\\nСкачивание не требует ОЗУ для инференса. Активация проверяет ресурсы отдельно."
        sheet("Распознавание вокала",summary,actions+listOf("Импорт файла" to {whisperPicker.launch(arrayOf("*/*"))}))
    }

'''+s[b:];p.write_text(s)
# Hide exact duplicate embedded art globally, without rewriting the music file.
edit(p,'    private val missingCovers=android.util.LruCache<String,Boolean>(64)', '''    private val missingCovers=android.util.LruCache<String,Boolean>(64)
    private var artworkGeneration=0L
    private fun artworkPrefs()=getSharedPreferences("artwork_ui",MODE_PRIVATE)
    private fun isHiddenArtwork(bytes:ByteArray):Boolean {
        val blocked=artworkPrefs().getStringSet("hidden",emptySet()).orEmpty()
        return blocked.isNotEmpty()&&MediaFeedbackPolicy.artworkHash(bytes) in blocked
    }
    private fun refreshArtwork(){artworkGeneration++;coverToken++;coverCache.evictAll();missingCovers.evictAll();miniArtworkGate.select(null);render()}
    private fun hideArtwork(t:Track){
        val id=(libraryIndex.get(t.group)?:t).uri
        sheet("Скрыть повторяющуюся обложку?","Одинаковые по байтам изображения будут скрыты во всей медиатеке. Аудиофайлы и их теги не изменяются.",listOf("Скрыть эту обложку везде" to {
            io.execute{
                val hash=runCatching{val r=MediaMetadataRetriever();try{r.setDataSource(applicationContext,Uri.parse(id));val bytes=r.embeddedPicture?:error("Нет обложки");require(bytes.size<=12*1024*1024){"Обложка слишком большая"};MediaFeedbackPolicy.artworkHash(bytes)}finally{runCatching{r.release()}}}
                runOnUiThread{if(!isDestroyed&&!isFinishing)hash.onSuccess{value->
                    val set=artworkPrefs().getStringSet("hidden",emptySet()).orEmpty().toMutableSet()
                    if(value !in set&&set.size>=512){toast("Лимит скрытых обложек. Сбросьте список в настройках.");return@onSuccess}
                    set.add(value);artworkPrefs().edit().putStringSet("hidden",set).apply();refreshArtwork();toast("Обложка скрыта")
                }.onFailure{toast(it.message?:"Не удалось прочитать обложку")}}
            }
        }))
    }''')
edit(p,'        try{\n            coverIo.execute{\n                val bitmap=runCatching{val r=MediaMetadataRetriever();try{','        val generation=artworkGeneration\n        try{\n            coverIo.execute{\n                val bitmap=runCatching{val r=MediaMetadataRetriever();try{')
edit(p,'                    if(bytes.size>12*1024*1024)return@runCatching null','                    if(bytes.size>12*1024*1024||isHiddenArtwork(bytes))return@runCatching null')
edit(p,'                        if(bitmap==null)missingCovers.put(key,true)else coverCache.put(key,bitmap)','                        if(generation==artworkGeneration){if(bitmap==null)missingCovers.put(key,true)else coverCache.put(key,bitmap)}')
edit(p,'        val cached=coverCache.get(source.uri)','        val generation=artworkGeneration\n        val cached=coverCache.get(source.uri)')
edit(p,'if(bytes.size>12*1024*1024)return@runCatching null;val bounds=', 'if(bytes.size>12*1024*1024||isHiddenArtwork(bytes))return@runCatching null;val bounds=')
edit(p,'runOnUiThread{if(!isDestroyed){if(bitmap==null)missingCovers.put(source.uri,true)','runOnUiThread{if(!isDestroyed&&generation==artworkGeneration){if(bitmap==null)missingCovers.put(source.uri,true)')
edit(p,'                "Вырезать аудиофрагмент" to {if(current()?.uri==t.uri)clipDialog(t)},','''                "Вырезать аудиофрагмент" to {if(current()?.uri==t.uri)clipDialog(t)},
                "Определить песню по аудио" to {identifyOnline()},
                "Редактировать сведения" to {editTrackMetadata(t)},
                "Скрыть рекламную обложку" to {hideArtwork(t)},''')
edit(p,'private fun settingsScreen(){heading("Настройки и память");','''private fun settingsScreen(){heading("Настройки и память");if(artworkPrefs().getStringSet("hidden",emptySet()).orEmpty().isNotEmpty())body.addView(btn("Вернуть скрытые обложки"){sheet("Вернуть все обложки?","Список скрытых изображений будет сброшен.",listOf("Вернуть" to {artworkPrefs().edit().remove("hidden").apply();refreshArtwork()}))});''')
# Quick synchronization is opt-in. Preserve existing accurate path and measured timestamp guards.
edit(p,'    private fun autoSyncKnownLyrics(t:Track){','    private fun autoSyncKnownLyrics(t:Track,fast:Boolean=false){')
edit(p,'prepareSubtitleModel(live,rev,before){track->runAutoSyncKnownLyrics(track)}','prepareSubtitleModel(live,rev,before){track->runAutoSyncKnownLyrics(track,fast)}')
edit(p,'    private fun runAutoSyncKnownLyrics(t:Track){','    private fun runAutoSyncKnownLyrics(t:Track,fast:Boolean=false){')
edit(p,'stemWork("Синхронизация по вокалу…",{','stemWork(if(fast)"Быстрая синхронизация · один проход" else "Синхронизация по вокалу…",{')
edit(p,'val heard=WhisperLocal.transcribe(this,uri,input,language){updateWork(it)}','val heard=if(fast)WhisperLocal.transcribeFast(this,uri,input,language){updateWork(it)} else WhisperLocal.transcribe(this,uri,input,language){updateWork(it)}')
edit(p,'                    primary={align(stem)},\n                    alternate=if(stem!=null)({align(null)})else null,','                    primary={align(stem)},\n                    alternate=if(!fast&&stem!=null)({align(null)})else null,')
edit(p,'                actions.add(1,"Синхронизировать автоматически" to {autoSyncKnownLyrics(track)})','                actions.add(1,"Синхронизировать автоматически" to {autoSyncKnownLyrics(track)})\n                actions.add(2,"Быстрая синхронизация · один проход" to {autoSyncKnownLyrics(track,true)})')
p=src/'WhisperLocal.kt'
edit(p,'    internal fun transcribeProfile(','''    fun transcribeFast(c:Context,uri:Uri,stem:StemEngine.Bundle?,language:String,status:(String)->Unit):String=transcribeFile(c,uri,stem,language,null,model(c),status,fast=true)
    internal fun transcribeProfile(''')
edit(p,'weights:File,status:(String)->Unit):String{','weights:File,status:(String)->Unit,fast:Boolean=false):String{')
edit(p,'val beam=profile?.beam?:spec.beamSize(memory.availMem,memory.lowMemory,language);','val beam=profile?.beam?:if(fast)1 else spec.beamSize(memory.availMem,memory.lowMemory,language);')
# Kotlin trailing lambdas bind to the last argument; fast now follows status.
edit(p,'transcribeFile(c,uri,null,language,null,weights){status("Оригинал · "+it)}','transcribeFile(c,uri,null,language,null,weights,status={status("Оригинал · "+it)})')
edit(p,'transcribeFile(c,uri,stem,language,null,weights){status("Вокал · "+it)}','transcribeFile(c,uri,stem,language,null,weights,status={status("Вокал · "+it)})')
print('PASS: auto language, separate model download, portable JNI, artwork hiding and opt-in quick sync')
