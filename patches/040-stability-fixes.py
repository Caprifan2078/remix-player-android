#!/usr/bin/env python3
"""Stability, memory-budget, widget, search, and supply-chain fixes after review 0.66."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
src = root / 'app/src/main/java/app/remix/player'


def replace_file(path, old, new):
    s = path.read_text()
    assert s.count(old) == 1, (path.name, old[:120], s.count(old))
    path.write_text(s.replace(old, new))


def replace(name, old, new):
    replace_file(src / name, old, new)


# 1. Demucs memory budget: 4 GiB free RAM blocked separation on most 6-8 GiB phones.
replace("ModelMemoryBudget.kt",
        '    const val MIN_FREE = 4L*1024*1024*1024',
        '''    // Large models (Demucs 136-166 MiB, AST ~345 MiB) need a realistic free-RAM margin.
    // canStart still requires bytes <= available/4, so a 345 MiB AST model needs ~1.4 GiB
    // while Demucs works from ~1 GiB available instead of requiring 4 GiB.
    const val MIN_FREE = 1L*1024*1024*1024''')

# 2. AST FP32 model (~345 MiB) now has the same memory preflight and ORT options as StemEngine.
replace_file(src / "AstGenreModel.kt",
             '''    private fun <T> session(file:File,work:(OrtSession)->T):T {
        require(file.isFile){"Установите AST из каталога"}
        return OrtSession.SessionOptions().use{opts->opts.setIntraOpNumThreads(2);opts.setInterOpNumThreads(1);OrtEnvironment.getEnvironment().createSession(file.absolutePath,opts).use{s->''',
             '''    private fun checkMemory(c:Context,bytes:Long){
        val am=c.getSystemService(Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        val info=android.app.ActivityManager.MemoryInfo();am.getMemoryInfo(info)
        require(ModelMemoryBudget.canStart(bytes,info.availMem,info.lowMemory)){"Недостаточно доступной ОЗУ для запуска AST-модели. Освободите память и повторите попытку."}
    }
    private fun <T> session(c:Context,file:File,work:(OrtSession)->T):T {
        require(file.isFile){"Установите AST из каталога"};checkMemory(c,file.length())
        return OrtSession.SessionOptions().use{opts->opts.setIntraOpNumThreads(2);opts.setInterOpNumThreads(1);if(file.length()>32L*1024*1024){opts.setCPUArenaAllocator(false);opts.setMemoryPatternOptimization(false)};OrtEnvironment.getEnvironment().createSession(file.absolutePath,opts).use{s->''')
replace("AstGenreModel.kt",
        'require(entry.kind==ModelCatalog.Kind.GENRE&&entry.sha256!=null);val tmp=File(c.filesDir,"genre-"+java.util.UUID.randomUUID()+".tmp")',
        'require(entry.kind==ModelCatalog.Kind.GENRE&&entry.sha256!=null);checkMemory(c,entry.sizeMb.toLong()*1024*1024);val tmp=File(c.filesDir,"genre-"+java.util.UUID.randomUUID()+".tmp")')
replace("AstGenreModel.kt",
        'try{CatalogDownload.fetch(entry,tmp,progress);session(tmp){s->infer(s,FloatArray(AstGenreCore.FRAMES*AstGenreCore.BINS))};check(tmp.renameTo(model(c))){"Не удалось установить модель"}}finally{tmp.delete()}',
        'try{CatalogDownload.fetch(entry,tmp,progress);session(c,tmp){s->infer(s,FloatArray(AstGenreCore.FRAMES*AstGenreCore.BINS))};check(tmp.renameTo(model(c))){"Не удалось установить модель"}}finally{tmp.delete()}')
replace("AstGenreModel.kt",
        'fun classify(c:Context,uri:Uri,status:(String)->Unit):AstGenreCore.Result = session(model(c)){s->classify(c,uri,s,status)}',
        'fun classify(c:Context,uri:Uri,status:(String)->Unit):AstGenreCore.Result = session(c,model(c)){s->classify(c,uri,s,status)}')
replace("AstGenreModel.kt",
        'return session(model(c)){s->uris.mapIndexed{i,id->',
        'return session(c,model(c)){s->uris.mapIndexed{i,id->')

# 3. WorkGate is process-wide: cancel must find the active ticket after Activity recreation.
replace("WorkGate.kt",
        '    @Synchronized fun cancel(t:Ticket){if(active===t){t.cancelled=true;t.thread?.interrupt()}}',
        '''    @Synchronized fun cancel(t:Ticket){if(active===t){t.cancelled=true;t.thread?.interrupt()}}
    @Synchronized fun cancelCurrent():Boolean{val t=active?:return false;t.cancelled=true;t.thread?.interrupt();return true}''')

# 4. MainActivity: cancellation, dynamic labels, auto-lyrics UI feedback and dedicated network queue.
replace("MainActivity.kt",
        '    private fun cancelWork(){workTicket?.let{workGate.cancel(it);stemStatus="Отмена…"}}',
        '    private fun cancelWork(){if(workGate.cancelCurrent())stemStatus="Отмена…"}')
replace("MainActivity.kt",
        '    private val stemIo=Executors.newSingleThreadExecutor()',
        '''    private val stemIo=Executors.newSingleThreadExecutor()
    private val lyricsIo=Executors.newSingleThreadExecutor()''')
replace("MainActivity.kt",
        '''        lyricsBusy=true
        io.execute{val result=runCatching{LyricsLookup.fetch(title,artist,seconds)}''',
        '''        lyricsBusy=true;handler.post{if(!isDestroyed&&!isFinishing)render()}
        lyricsIo.execute{val result=runCatching{LyricsLookup.fetch(title,artist,seconds)}''')
replace("MainActivity.kt",
        'cancelWork();stemIo.shutdown();super.onDestroy()',
        'cancelWork();stemIo.shutdown();lyricsIo.shutdownNow();super.onDestroy()')
replace("MainActivity.kt",
        '.setNeutralButton("Все 40"){_,_->confirm(builtIn)}',
        '.setNeutralButton("Все ${builtIn.size}"){_,_->confirm(builtIn)}')
replace("MainActivity.kt",
        '.setNeutralButton("Все 30"){_,_->confirmBatch(source,styles)}',
        '.setNeutralButton("Все ${styles.size}"){_,_->confirmBatch(source,styles)}')

# 5. SAF CreateDocument callbacks: do not leave empty user files when the pending request is gone/busy.
replace("MainActivity.kt",
        '''        }else if(dest!=null)toast("Экспорт отменён: источник изменился или занята обработка")''',
        '''        }else if(dest!=null){runCatching{contentResolver.delete(dest,null,null)};toast("Экспорт отменён: источник изменился, занята обработка или приложение было пересоздано")}''')
replace("MainActivity.kt",
        '''){toast("Текст сохранён")}}''',
        '''){toast("Текст сохранён")}else if(dest!=null)runCatching{contentResolver.delete(dest,null,null)}}''')
replace("MainActivity.kt",
        '''        }){toast("Дорожки сохранены в ZIP")}
    }''',
        '''        }){toast("Дорожки сохранены в ZIP")}else if(dest!=null)runCatching{contentResolver.delete(dest,null,null)}
    }''')
replace("MainActivity.kt",
        '''        if(dest!=null&&!stemBusy) runCatching{exportLibrary(dest)}.onFailure{toast(it.message?:"Не удалось подготовить архив");runCatching{contentResolver.delete(dest,null,null)}}''',
        '''        if(dest!=null&&!stemBusy) runCatching{exportLibrary(dest)}.onFailure{toast(it.message?:"Не удалось подготовить архив");runCatching{contentResolver.delete(dest,null,null)}}else if(dest!=null)runCatching{contentResolver.delete(dest,null,null)}''')

# 6. Pulse widget refresh on mixer start/stop/finish/error.
replace("MixerService.kt",
        'val token=generation.begin();request=Request(token,source,title,bundle.dir.name,frame.coerceIn(0,bundle.frames-1),bundle.frames,gains.copyOf())',
        '''val token=generation.begin();request=Request(token,source,title,bundle.dir.name,frame.coerceIn(0,bundle.frames-1),bundle.frames,gains.copyOf())
        runCatching{PulseWidget.refresh(context)}''')
replace("MixerService.kt",
        'catch(e:Exception){finish(token,e.message?:"Не удалось запустить микшер");throw e}',
        'catch(e:Exception){finish(token,e.message?:"Не удалось запустить микшер");runCatching{PulseWidget.refresh(context)};throw e}')
replace("MixerService.kt",
        'val attached=player!=null;finish(token);if(attached)context.stopService(Intent(context,MixerService::class.java))}',
        'val attached=player!=null;finish(token);runCatching{PulseWidget.refresh(context)};if(attached)context.stopService(Intent(context,MixerService::class.java))}')
replace("MixerService.kt",
        'if(MixerSession.finish(token)){owned=null;stopForeground(STOP_FOREGROUND_REMOVE);stopSelf()}else if(MixerSession.request==null)stopSelf();return START_NOT_STICKY',
        'if(MixerSession.finish(token)){owned=null;stopForeground(STOP_FOREGROUND_REMOVE);stopSelf()}else if(MixerSession.request==null)stopSelf();runCatching{PulseWidget.refresh(this)};return START_NOT_STICKY')
replace("MixerService.kt",
        'p=LiveStemPlayer(applicationContext,b,r.gains){handler.post{if(MixerSession.finish(token,p.failure)){owned=null;stopForeground(STOP_FOREGROUND_REMOVE);stopSelf()}}}',
        'p=LiveStemPlayer(applicationContext,b,r.gains){handler.post{if(MixerSession.finish(token,p.failure)){owned=null;stopForeground(STOP_FOREGROUND_REMOVE);stopSelf()};runCatching{PulseWidget.refresh(this@MixerService)}}}')
replace("MixerService.kt",
        '}catch(e:Exception){MixerSession.finish(token,e.message?:"Ошибка микшера");owned=null;stopForeground(STOP_FOREGROUND_REMOVE);stopSelf()}',
        '}catch(e:Exception){MixerSession.finish(token,e.message?:"Ошибка микшера");owned=null;stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();runCatching{PulseWidget.refresh(this)}}')
replace("MixerService.kt",
        'override fun onDestroy(){handler.removeCallbacks(sleepCheck);owned?.let{MixerSession.finish(it)};owned=null;runCatching{unregisterReceiver(noisy)};super.onDestroy()}',
        'override fun onDestroy(){handler.removeCallbacks(sleepCheck);owned?.let{MixerSession.finish(it)};owned=null;runCatching{unregisterReceiver(noisy)};runCatching{PulseWidget.refresh(this)};super.onDestroy()}')

# 7. LyricsLookup cancellation check inside the read loop.
replace("LyricsLookup.kt",
        'while(true){val n=input.read(b);if(n<0)break;total+=n;',
        'while(true){check(!Thread.currentThread().isInterrupted){"Отменено"};val n=input.read(b);if(n<0)break;total+=n;')

# 8. Search: do not overwrite the incremental cache with the alternate-layout result.
replace_file(src / "LibrarySearch.kt",
             '''    @Synchronized fun find(query:String):Map<String,Match<T>>{
        val direct=findTerms(terms(query))
        if(direct.isNotEmpty())return direct
        val corrected=alternateLayout(query)?:return direct
        val alternative=terms(corrected)
        return if(alternative.isEmpty()||alternative==terms(query))direct else findTerms(alternative)
    }
    private fun terms(query:String)=normalize(query).split(' ').filter{it.isNotEmpty()}.distinct()
    private fun findTerms(terms:List<String>):Map<String,Match<T>>{
        val old=previousTerms
        if(old==terms)return previousResult
        if(terms.isEmpty()){
            previousTerms=terms
            previousResult=roots.mapValues{(_,root)->Match(root,true,emptyList())}
            return previousResult
        }
        // Every previous term must still be implied by a new term. Otherwise a deleted
        // word or changed spelling can bring back groups, so start from the entire index.
        val keys=if(old!=null&&old.isNotEmpty()&&old.all{prior->terms.any{it.contains(prior)}})previousResult.keys else roots.keys
        val out=linkedMapOf<String,Match<T>>()
        for(key in keys){
            val root=roots.getValue(key)
            val originalMatches=terms.all{rootText.getValue(key).contains(it)}
            // All children include the original text. If it matches, all children do too.
            val versions=if(originalMatches)allVersions[key].orEmpty()else{
                var matched:MutableList<T>?=null
                for(row in versionRows[key].orEmpty()){
                    if(terms.all{row.text.contains(it)}){
                        if(matched==null)matched=ArrayList()
                        matched.add(row.item)
                    }
                }
                matched?:emptyList()
            }
            if(originalMatches||versions.isNotEmpty())out[key]=Match(root,originalMatches,versions)
        }
        previousTerms=terms;previousResult=out
        return out
    }''',
             '''    @Synchronized fun find(query:String):Map<String,Match<T>>{
        val directTerms=terms(query)
        if(previousTerms==directTerms)return previousResult
        val direct=computeTerms(directTerms,previousTerms,previousResult)
        val corrected=if(direct.isEmpty())alternateLayout(query) else null
        val alternative=corrected?.let{terms(it)}
        // Cache the final answer under the original query terms; the alternate layout is
        // computed from the full index so a speculative pass never pollutes incremental keys.
        val result=if(alternative!=null&&alternative.isNotEmpty()&&alternative!=directTerms)computeTerms(alternative,null,emptyMap())else direct
        previousTerms=directTerms;previousResult=result
        return result
    }
    private fun terms(query:String)=normalize(query).split(' ').filter{it.isNotEmpty()}.distinct()
    private fun computeTerms(terms:List<String>,old:List<String>?,oldResult:Map<String,Match<T>>):Map<String,Match<T>>{
        if(terms.isEmpty())return roots.mapValues{(_,root)->Match(root,true,emptyList())}
        // Every previous term must still be implied by a new term. Otherwise a deleted
        // word or changed spelling can bring back groups, so start from the entire index.
        val keys=if(old!=null&&old.isNotEmpty()&&old.all{prior->terms.any{it.contains(prior)}})oldResult.keys else roots.keys
        val out=linkedMapOf<String,Match<T>>()
        for(key in keys){
            val root=roots.getValue(key)
            val originalMatches=terms.all{rootText.getValue(key).contains(it)}
            // All children include the original text. If it matches, all children do too.
            val versions=if(originalMatches)allVersions[key].orEmpty()else{
                var matched:MutableList<T>?=null
                for(row in versionRows[key].orEmpty()){
                    if(terms.all{row.text.contains(it)}){
                        if(matched==null)matched=ArrayList()
                        matched.add(row.item)
                    }
                }
                matched?:emptyList()
            }
            if(originalMatches||versions.isNotEmpty())out[key]=Match(root,originalMatches,versions)
        }
        return out
    }''')

# 9. TrackAnalyzer: mono.finish() was called on every PCM frame for mono/multichannel files.
replace("TrackAnalyzer.kt",
        'if(channels==2)mono.frame(l,r)else{mono.finish();analyzer.sample(sum/channels)}',
        'if(channels==2)mono.frame(l,r)else analyzer.sample(sum/channels)')

# 10. Supply chain: pin whisper.cpp to the exact commit behind the v1.7.6 tag.
replace_file(root / 'scripts/build-whisper-android.sh',
             '''git clone --depth 1 --branch v1.7.6 https://github.com/ggml-org/whisper.cpp.git "$work/source"
git -C "$work/source" rev-parse HEAD''',
             '''whisper_commit=a8d002cfd879315632a579e73f0148d06959de36
git init -q "$work/source"
git -C "$work/source" fetch -q --depth 1 https://github.com/ggml-org/whisper.cpp.git "$whisper_commit"
git -C "$work/source" checkout -q --detach FETCH_HEAD
test "$(git -C "$work/source" rev-parse HEAD)" = "$whisper_commit"''')

print("PASS: memory budget, AST preflight, WorkGate cancellation, widget refresh, lyrics UX, search cache, PCM analyzer, pinned whisper.cpp")
