from pathlib import Path
import sys
root=Path(sys.argv[1]); src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text(); assert s.count(a)==1,(str(p),a[:110],s.count(a));p.write_text(s.replace(a,b))
p=src/'WhisperDownload.kt'
# Bound stalled reads; the existing range retry preserves partial bytes on timeouts.
edit(p,'c.connectTimeout=15000;c.readTimeout=20000','c.connectTimeout=5000;c.readTimeout=1500')
p=src/'LyricTranslation.kt'
edit(p,'        val out = ArrayList<String>(lines.size)\n        var i = 0','''        // Reuse only identical request context, not isolated words in different verses.
        val memo=LinkedHashMap<String,String>(16,.75f,true)
        var memoChars=0
        fun translateBlock(text:String):String {
            cancelled();memo[text]?.let{return it}
            val response=request(text);cancelled()
            if(response.isNotBlank()&&text.length+response.length<=32000){
                memo[text]=response;memoChars+=text.length+response.length
                while(memo.size>256||memoChars>256000){val it=memo.entries.iterator();val oldest=it.next();memoChars-=oldest.key.length+oldest.value.length;it.remove()}
            }
            return response
        }
        val out = ArrayList<String>(lines.size)
        var i = 0''')
edit(p,'translateLong(lines[i],request)','translateLong(lines[i],::translateBlock)')
edit(p,'val response = request(block.joinToString("\\n"))','val response = translateBlock(block.joinToString("\\n"))')
edit(p,'else request(line)).trim()','else translateBlock(line)).trim()')
p=src/'TranscriptReuse.kt'
edit(p,'/** Bounded memory-only LRU: at most eight results and 400,000 UTF-16 code units. Reuse requires identical decoded PCM and decode settings. */\ninternal class TranscriptReuse {','''/** Optional private on-disk cache; entries are versioned, bounded and checksum-verified. */
internal class TranscriptReuse(private val directory:File?=null) {''')
edit(p,'@Synchronized fun get(key:Key):String?{cancelled();return cache[key]}','''@Synchronized fun get(key:Key):String?{
        cancelled();cache[key]?.let{return it}
        val raw=readDisk(key)?:return null
        remember(key,raw);return raw
    }''')
edit(p,'    @Synchronized fun put(key:Key,raw:String){\n        cancelled()','''    @Synchronized fun put(key:Key,raw:String){
        cancelled();remember(key,raw)
        if(raw.isNotBlank()&&raw.length<=200_000)writeDisk(key,raw)
        else try{diskFile(key)?.delete()}catch(_:SecurityException){}
    }
    private fun remember(key:Key,raw:String){''')
edit(p,'    companion object {','''    private fun digest(bytes:ByteArray)=MessageDigest.getInstance("SHA-256").digest(bytes)
    private fun diskFile(key:Key):File? {
        val dir=directory?:return null
        if(!key.pcmSha.matches(Regex("[a-f0-9]{64}"))||!key.modelSha.matches(Regex("[a-f0-9]{64}"))||!key.language.matches(Regex("[a-z]{2,4}"))||key.beam !in 1..5)return null
        val identity="v1|${key.pcmSha}|${key.modelSha}|${key.language}|${key.beam}|${key.vocals}"
        return File(dir,digest(identity.toByteArray(Charsets.UTF_8)).joinToString(""){"%02x".format(Locale.ROOT,it)})
    }
    private fun readDisk(key:Key):String? {
        val file=diskFile(key)?:return null
        try {
            if(!file.isFile)return null
            val length=file.length();if(length !in 37..800036L){file.delete();return null}
            val value=java.io.DataInputStream(file.inputStream().buffered()).use{input->
                if(input.readInt()!=0x52505431)return null
                val expected=ByteArray(32);input.readFully(expected)
                val bytes=ByteArray((length-36).toInt());input.readFully(bytes)
                if(input.read()!=-1||!MessageDigest.isEqual(expected,digest(bytes)))return null
                bytes.toString(Charsets.UTF_8).takeIf{it.isNotBlank()&&it.length<=200000}
            }
            cancelled();if(value!=null)file.setLastModified(System.currentTimeMillis());return value
        }catch(e:IOException){cancelled();return null}catch(e:SecurityException){cancelled();return null}
    }
    private fun writeDisk(key:Key,raw:String){
        val file=diskFile(key)?:return
        val dir=file.parentFile?:return
        try{
            val bytes=raw.toByteArray(Charsets.UTF_8);if(bytes.size>800000)return
            if(!dir.isDirectory&&!dir.mkdirs())return
            val tmp=File.createTempFile("transcript-",".tmp",dir)
            try{
                java.io.DataOutputStream(tmp.outputStream().buffered()).use{out->out.writeInt(0x52505431);out.write(digest(bytes));out.write(bytes)}
                cancelled();java.nio.file.Files.move(tmp.toPath(),file.toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE,java.nio.file.StandardCopyOption.REPLACE_EXISTING)
            }finally{tmp.delete()}
            var bytesOnDisk=0L
            dir.listFiles()?.filter{it.isFile&&it.name.matches(Regex("[a-f0-9]{64}"))}?.sortedByDescending{it.lastModified()}?.forEachIndexed{i,f->
                bytesOnDisk+=f.length();if(i>=32||bytesOnDisk>16L*1024*1024)f.delete()
            }
            dir.listFiles()?.filter{it.name.startsWith("transcript-")&&it.name.endsWith(".tmp")&&System.currentTimeMillis()-it.lastModified()>86400000L}?.forEach{it.delete()}
        }catch(e:IOException){cancelled()}catch(e:SecurityException){cancelled()}
    }
    companion object {''')
p=src/'WhisperLocal.kt'
edit(p,'    private val lastTranscript=TranscriptReuse()','    private fun transcriptCache(c:Context)=TranscriptReuse(File(c.cacheDir,"whisper-transcripts-v1"))')
edit(p,'val cacheKey=if(profile==null&&tmp!=null&&weights==model(c)){','val cache=transcriptCache(c);val cacheKey=if(profile==null&&weights==model(c)){')
edit(p,'TranscriptReuse.Key(it,spec.sha,language,beam,false)','TranscriptReuse.Key(it,spec.sha,language,beam,stem!=null)')
edit(p,'lastTranscript.get(key)','cache.get(key)');edit(p,'lastTranscript.put(cacheKey,it)','cache.put(cacheKey,it)')
# Reuse the already downloaded model only after checking its full content hash.
edit(p,'''        checkMemory(c,spec)
        require(c.filesDir.usableSpace>spec.size+32L*1024*1024){"Недостаточно места для временной модели"}
        val tmp=File(c.filesDir,"whisper-quality-"+java.util.UUID.randomUUID()+".bin")''','''        checkMemory(c,spec)
        val staged=stagedModel(c,spec)
        if(isStaged(c,spec)){
            status("Проверка скачанной модели "+spec.id)
            if(VerifiedDownload.matches(staged,spec.sha)){
                check(!Thread.currentThread().isInterrupted)
                return work(staged)
            }
        }
        require(c.filesDir.usableSpace>spec.size+32L*1024*1024){"Недостаточно места для временной модели"}
        val tmp=File(c.filesDir,"whisper-quality-"+java.util.UUID.randomUUID()+".bin")''')

# Staged comparison models still require RAM, but no second model download.
p=src/'WhisperModelSpec.kt'
edit(p,'fun musicOptions(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long):List<Model> {','fun musicOptions(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long,stagedIds:Set<String> = emptySet()):List<Model> {')
edit(p,'.filter{it.id!=current.id&&fit(it,availableRam,lowMemory,freeStorage,null)==Fit.READY}', '.filter{it.id!=current.id&&fit(it,availableRam,lowMemory,freeStorage,if(it.id in stagedIds)it.id else null)==Fit.READY}')
p=src/'MainActivity.kt'
edit(p,'        val options=WhisperModelSpec.musicOptions(currentModel,info.availMem,info.lowMemory,filesDir.usableSpace)','''        fun comparisonOptions(mem:android.app.ActivityManager.MemoryInfo):List<WhisperModelSpec.Model>{
            val staged=WhisperModelSpec.models.filter{WhisperLocal.isStaged(this,it)}.map{it.id}.toSet()
            return WhisperModelSpec.musicOptions(currentModel,mem.availMem,mem.lowMemory,filesDir.usableSpace,staged)
        }
        val options=comparisonOptions(info)''')
edit(p,'spec !in WhisperModelSpec.musicOptions(currentModel,fresh.availMem,fresh.lowMemory,filesDir.usableSpace)','spec !in comparisonOptions(fresh)')
edit(p,'inputs.add("Выделенный вокал · скачать и распознать" to {run(stem)})','inputs.add("Выделенный вокал · распознать" to {run(stem)})')
edit(p,'inputs.add("Оригинальный микс · скачать и распознать" to {run(null)})','inputs.add("Оригинальный микс · распознать" to {run(null)})')
edit(p,'"\\nВременная загрузка: "+(spec.size/1000000)+" МБ. Текущая "','"\\n"+(if(WhisperLocal.isStaged(this,spec))"Скачанная модель будет проверена; при ошибке потребуется повторное скачивание." else "Временная загрузка: "+(spec.size/1000000)+" МБ.")+" Текущая "')
# Route every subtitle setup through the staged file; never download an already staged model.
p=src/'MainActivity.kt'
edit(p,'        val best=choice.replacement\n        val actions=mutableListOf<Pair<String,()->Unit>>()','''        val staged=WhisperModelSpec.models.filter{it.id!=active?.id&&!it.weakRussian&&WhisperLocal.isStaged(this,it)}
        val stagedReady=WhisperModelSpec.recommendRussian(mem.availMem,mem.lowMemory,Long.MAX_VALUE,active?.id)?.takeIf{it in staged}
            ?:staged.filter{!mem.lowMemory&&mem.availMem>=it.minFreeRam}.minByOrNull{it.minFreeRam}
        val stageOnly=if(choice.replacement==null&&staged.isEmpty()&&active?.weakRussian!=false)WhisperModelSpec.recommendRussian(Long.MAX_VALUE,false,filesDir.usableSpace,active?.id) else null
        val best=stagedReady?:choice.replacement?:stageOnly
        val actions=mutableListOf<Pair<String,()->Unit>>()''')
a='''        if(best!=null)actions.add(("Скачать и продолжить · "+best.size/1_000_000+" МБ") to download@{'''
b='''        if(best!=null)actions.add((if(WhisperLocal.isStaged(this,best))"Активировать скачанную модель и продолжить" else if(stageOnly==best)"Скачать без запуска · "+best.size/1_000_000+" МБ" else "Скачать и продолжить · "+best.size/1_000_000+" МБ") to download@{'''
edit(p,a,b)
a='''            if(latest.replacement!=best){prepareSubtitleModel(t,revision,before,ready);return@download}
            if(WhisperModelSpec.fit(best,fresh.availMem,fresh.lowMemory,filesDir.usableSpace,null)!=WhisperModelSpec.Fit.READY){
                toast("Недостаточно свободной памяти или места");return@download
            }
            stemWork("Whisper "+best.id+" · подключение",{WhisperLocal.downloadStatus(this,best){updateWork(it)}}){_->'''
b='''            val alreadyStaged=WhisperLocal.isStaged(this,best)
            if(!alreadyStaged&&!MediaFeedbackPolicy.canStage(best.size,filesDir.usableSpace)){toast("Недостаточно места для скачивания");return@download}
            stemWork("Whisper "+best.id+" · подготовка",{
                WhisperLocal.stageDownload(this,best){updateWork(it)}
                val now=memory()
                if(stageOnly==best||now.lowMemory||now.availMem<best.minFreeRam)false else {updateWork("Whisper · активация модели");WhisperLocal.activateStaged(this,best);true}
            }){activated->'''
edit(p,a,b)
edit(p,'                    else toast("Модель готова. Композиция изменилась.")','                    else if(!activated)toast("Модель скачана. Активируйте её после освобождения ОЗУ.") else toast("Модель готова. Композиция изменилась.")')
edit(p,'        actions.add("Выбрать другую модель" to {whisperModelDialog()})','''        actions.add("Скачать модель без запуска · независимо от ОЗУ" to {whisperModelDialog()})
        actions.add("Выбрать другую модель" to {whisperModelDialog()})''')
# Do not leave a stale claim about the download while RAM is low.
edit(p,'return SubtitlePreparation.describe(installed,fresh.availMem,fresh.totalMem,fresh.lowMemory,filesDir.usableSpace)','return SubtitlePreparation.describe(installed,fresh.availMem,fresh.totalMem,fresh.lowMemory,filesDir.usableSpace)+"\\nСкачивание доступно отдельно от запуска. Скачанных моделей: "+WhisperModelSpec.models.count{WhisperLocal.isStaged(this,it)}+(if(stagedReady!=null)"\\nГотова к активации: "+stagedReady.title else "")')
p=src/'WaveDiskCache.kt'
edit(p,'onInvalidated:()->Unit={},onPreview:','onInvalidated:()->Unit={},allowDecode:Boolean=true,onPreview:')
edit(p,'val key=fingerprint(c,u)?:return WaveReader.read(c,u,onPreview)?.takeUnless{Thread.currentThread().isInterrupted}','val key=fingerprint(c,u)?:return if(allowDecode)WaveReader.read(c,u,onPreview)?.takeUnless{Thread.currentThread().isInterrupted} else null')
edit(p,'        // Even incomplete/failed decodes','        if(!allowDecode)return null\n        // Even incomplete/failed decodes')
p=src/'MainActivity.kt'
edit(p,'    private var waveRetryAt=0L','    private var waveRetryAt=0L\n    private var waveReadingCacheOnly=false\n    private var waveDeferredUri:String?=null')
edit(p,'waveEpoch++;waveJob?.cancel(true);waveJob=null;waveIo.queue.clear();waveKey=null','waveEpoch++;waveJob?.cancel(true);waveJob=null;waveReadingCacheOnly=false;waveIo.queue.clear();waveKey=null')
edit(p,'''        if(stemBusy&&uiStarted&&screen=="Плеер"&&!MixerSession.active){
            val uri=current()?.uri
            if(waveJob!=null||waveKey!=uri)cancelWave()
            return
        }''','''        val cacheOnly=stemBusy
        if(cacheOnly&&waveJob!=null&&!waveReadingCacheOnly){cancelWave();waveDecodeGate.reset()}
        if(!cacheOnly)waveDeferredUri=null''')
edit(p,'if(t==null){waveDecodeGate.reset();waveRetryUri=null;','if(t==null){waveDeferredUri=null;waveDecodeGate.reset();waveRetryUri=null;')
edit(p,'if(waveRetryUri!=t.uri){waveRetryUri=t.uri;waveFailures=0;waveRetryAt=0L}','if(waveRetryUri!=t.uri){waveDeferredUri=null;waveRetryUri=t.uri;waveFailures=0;waveRetryAt=0L}')
edit(p,'if(waveJob!=null&&p.playbackState==Player.STATE_BUFFERING)','if(waveJob!=null&&!waveReadingCacheOnly&&p.playbackState==Player.STATE_BUFFERING)')
edit(p,'        if(waveKey!=null)cancelWave()\n        val bar=seek as WaveSeekBar','        if(waveKey!=null)cancelWave()\n        if(cacheOnly&&waveDeferredUri==t.uri)return\n        val bar=seek as WaveSeekBar')
edit(p,'if(waveFailures>=2||android.os.SystemClock.elapsedRealtime()<waveRetryAt)return','if(!cacheOnly&&(waveFailures>=2||android.os.SystemClock.elapsedRealtime()<waveRetryAt))return')
edit(p,'if(!waveDecodeGate.allow(t.uri,ready,p.playWhenReady,p.isPlaying,android.os.SystemClock.elapsedRealtime()))return','if(!cacheOnly&&!waveDecodeGate.allow(t.uri,ready,p.playWhenReady,p.isPlaying,android.os.SystemClock.elapsedRealtime()))return')
edit(p,'cancelWave();waveKey=t.uri','cancelWave();waveKey=t.uri;waveReadingCacheOnly=cacheOnly')
edit(p,'current()?.uri==uri&&!MixerSession.active&&!stemBusy','current()?.uri==uri&&!MixerSession.active&&(cacheOnly||!stemBusy)')
edit(p,'onInvalidated={invalidated=true;mailbox.take()})','onInvalidated={invalidated=true;mailbox.take()},allowDecode=!cacheOnly)')
edit(p,'else{if(invalidated)bar.setWaveform(null);waveFailures++;','else if(cacheOnly){waveDeferredUri=uri;waveKey=null;waveDecodeGate.reset()}\n                    else{if(invalidated)bar.setWaveform(null);waveFailures++;')
edit(p,'                    waveJob=null\n                }','                    waveJob=null;waveReadingCacheOnly=false\n                }')
print('PASS: bounded HTTP reads, persistent transcript cache, staged subtitle model, cache-only wave and repeated translation context')
