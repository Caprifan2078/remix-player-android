#!/usr/bin/env python3
from pathlib import Path
import sys
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
def replace(name,a,b):
 p=src/name;s=p.read_text();assert s.count(a)==1,(name,a[:100],s.count(a));p.write_text(s.replace(a,b))
# Use publisher-pinned FP32 AST rather than the INT8 ConvInteger graph that fails on Android CPU.
replace("ModelCatalog.kt",'Entry("ast-gtzan-int8","AST · 10 музыкальных жанров"','Entry("ast-gtzan-fp32","AST · 10 музыкальных жанров"')
replace("ModelCatalog.kt","/onnx/model_int8.onnx","/onnx/model.onnx")
replace("ModelCatalog.kt",',90,"BSD-3-Clause (метаданные издателя)","f7322d9c9a0d40e01bb4fc2feb303864bbfb93b0264e654e2a37f413b86a31bf"',',345,"BSD-3-Clause (метаданные издателя)","71bbd4bd350fdee6c6940778a5a9c85471628cec91a505bad1d4f5cd6b3fb673"')
replace("CatalogDownload.kt","val max=if(entry.kind==ModelCatalog.Kind.SEPARATOR)600L*1024*1024 else 128L*1024*1024","val max=when(entry.kind){ModelCatalog.Kind.SEPARATOR->600L*1024*1024;ModelCatalog.Kind.GENRE->400L*1024*1024;ModelCatalog.Kind.SPEECH->128L*1024*1024}")
# DNS recovery in both model downloaders; integrity and cancellation errors are not retried.
p=src/'VerifiedDownload.kt'
s=p.read_text()
assert 'object ModelDnsRetry' not in s
p.write_text(s+'''
/** Retry DNS resolution failures only; keep validation and cancellation fail-closed. */
internal object ModelDnsRetry {
    fun <T> run(pause:(Long)->Unit={Thread.sleep(it)},block:()->T):T {
        for(attempt in 0..2){
            check(!Thread.currentThread().isInterrupted){"Отменено"}
            try{return block()}catch(e:java.net.UnknownHostException){
                if(attempt==2||Thread.currentThread().isInterrupted)throw e
                try{pause(if(attempt==0)2000L else 5000L)}catch(cancel:InterruptedException){
                    Thread.currentThread().interrupt();throw cancel
                }
            }
        }
        error("Unreachable DNS retry state")
    }
}
''')
replace("CatalogDownload.kt",'''    fun fetch(entry:ModelCatalog.Entry,file:File,progress:(Int)->Unit){''','''    fun fetch(entry:ModelCatalog.Entry,file:File,progress:(Int)->Unit){
        require(entry in ModelCatalog.entries&&!file.exists())
        var high=-1
        ModelDnsRetry.run {
            fetchOnce(entry,file){p->if(p>high){high=p;progress(p)}}
        }
    }
    private fun fetchOnce(entry:ModelCatalog.Entry,file:File,progress:(Int)->Unit){''')
# Real Android logcat showed the app killed under severe memory pressure on both Demucs variants.
# A conservative free-memory preflight is a safety guard, not a proven peak usage bound.
p=src/'StemEngine.kt';s=p.read_text()
assert s.count('session(tmp){')==3
s=s.replace('session(tmp){','session(context,tmp){')
assert s.count('session(model(context)){')==1
s=s.replace('session(model(context)){','session(context,model(context)){')
assert s.count('session(modelFile){')==1
s=s.replace('session(modelFile){','session(context,modelFile){')
old='private fun <T> session(file:File, block:(OrtSession)->T):T {'
assert s.count(old)==1
s=s.replace(old,'''private fun checkModelMemory(context:Context,bytes:Long){
        val am=context.getSystemService(Context.ACTIVITY_SERVICE) as android.app.ActivityManager
        val info=android.app.ActivityManager.MemoryInfo();am.getMemoryInfo(info)
        require(ModelMemoryBudget.canStart(bytes,info.availMem,info.lowMemory)){"Недостаточно доступной ОЗУ для запуска модели. Освободите память и повторите попытку."}
    }
    private fun <T> session(context:Context,file:File, block:(OrtSession)->T):T {''')
s=s.replace('require(file.isFile){"Сначала импортируйте модель ONNX"}','require(file.isFile){"Сначала импортируйте модель ONNX"};checkModelMemory(context,file.length())')
old='opts.setIntraOpNumThreads(2);opts.setInterOpNumThreads(1);env.createSession(file.absolutePath,opts)'
assert s.count(old)==1
s=s.replace(old,'opts.setIntraOpNumThreads(2);opts.setInterOpNumThreads(1);if(file.length()>32L*1024*1024){opts.setCPUArenaAllocator(false);opts.setMemoryPatternOptimization(false)};env.createSession(file.absolutePath,opts)')
old='require(entry.kind==ModelCatalog.Kind.SEPARATOR&&entry.sha256!=null);val tmp='
assert s.count(old)==1
s=s.replace(old,'require(entry.kind==ModelCatalog.Kind.SEPARATOR&&entry.sha256!=null);checkModelMemory(context,entry.sizeMb.toLong()*1024*1024);val tmp=')
p.write_text(s)
# Install the extended multilingual artifact catalogue before compiling either app or host tests.
(src/'WhisperModelSpec.kt').write_bytes((Path(__file__).parent/'WhisperModelSpec.kt').read_bytes())
(src/'WhisperPcmWave.kt').write_bytes((Path(__file__).parent/'WhisperPcmWave.kt').read_bytes())
test=Path(sys.argv[1])/'tests/WhisperModel62Test.kt'
t=test.read_text()
old='check(models.map{it.id}==listOf("tiny","base","small"))'
assert t.count(old)==1
t=t.replace(old,'check(models.map{it.id}==listOf("tiny","base-q5_1","base","small-q5_1","small","medium-q5_0","large-v3-turbo-q5_0","large-v3-q5_0"))')
old='check(models.zipWithNext().all{(a,b)->a.size<b.size&&a.minFreeRam<b.minFreeRam})'
assert t.count(old)==1
t=t.replace(old,'check(models.map{it.size}.distinct().size==models.size&&models.zipWithNext().all{(a,b)->a.minFreeRam<=b.minFreeRam})')
old='check(WhisperModelSpec.maxBytes==487601967L)'
assert t.count(old)==1
t=t.replace(old,'check(WhisperModelSpec.maxBytes==1081140203L)')
# Keep the English path and memory guards; test every catalog model.
t=t.replace('    println("PASS:', '''    val mib=1024L*1024
    for(m in models){
        check(m.beamSize(m.minFreeRam,true,"ru")==1)
        check(m.beamSize(m.minFreeRam+511*mib,false,"ru")==1)
        val legacy=if(m.id=="tiny")1 else 3
        check(m.beamSize(m.minFreeRam+512*mib,false,"ru")==legacy)
        check(m.beamSize(m.minFreeRam+1024*mib,false,"ru")==if(m.id=="small")5 else legacy)
        check(m.beamSize(m.minFreeRam+1024*mib,false,"auto")==legacy)
        check(m.preserveInput("ru",false)==(m.id=="small"))
        check(!m.preserveInput("ru",true))
        check(!m.preserveInput("en",false))
        check(!m.preserveInput("auto",false))
        check(m.russianPrompt("ru")== (m.id in listOf("tiny","base")))
        check(!m.russianPrompt("en")&&!m.russianPrompt("auto"))
        check(m.beamSize(m.minFreeRam+1024*mib,false,"en")==if(m.id=="tiny")1 else 3)
    }
    val turbo=models.single{it.id=="large-v3-turbo-q5_0"}
    val base=models.single{it.id=="base"}
    val smallQ=models.single{it.id=="small"}
    check(WhisperModelSpec.qualityRetry(base,8L*1024*mib,false,8L*1024*mib)==turbo)
    check(WhisperModelSpec.qualityOptions(base,8L*1024*mib,false,8L*1024*mib).size==5)
    check(WhisperModelSpec.qualityOptions(base,2L*1024*mib,false,8L*1024*mib).map{it.id}==listOf("small","small-q5_1"))
    check(WhisperModelSpec.qualityOptions(base,2L*1024*mib,false,250*mib).map{it.id}==listOf("small-q5_1"))
    check(WhisperModelSpec.qualityOptions(turbo,Long.MAX_VALUE,false,Long.MAX_VALUE).isEmpty())
    check(WhisperModelSpec.qualityRetry(base,2L*1024*mib,false,8L*1024*mib)==smallQ)
    check(WhisperModelSpec.qualityRetry(base,1024*mib,false,8L*1024*mib)==null)
    check(WhisperModelSpec.qualityRetry(base,8L*1024*mib,true,8L*1024*mib)==null)
    check(WhisperModelSpec.qualityRetry(base,8L*1024*mib,false,0L)==null)
    check(WhisperModelSpec.qualityRetry(turbo,8L*1024*mib,false,8L*1024*mib)==null)
    check(WhisperModelSpec.recommend(8L*1024*mib,false,8L*1024*mib,null)==turbo)
    check(WhisperModelSpec.recommend(2L*1024*mib,false,8L*1024*mib,null)==smallQ)
    check(WhisperModelSpec.recommend(8L*1024*mib,true,8L*1024*mib,null)==null)
    check(WhisperModelSpec.recommend(0L,false,8L*1024*mib,null)==null)
    check(WhisperModelSpec.recommend(8L*1024*mib,false,0L,null)==null)
    check(WhisperModelSpec.recommend(8L*1024*mib,false,0L,"base")==base)
    for(m in models){
        check(WhisperModelSpec.fit(m,m.minFreeRam-1,false,Long.MAX_VALUE,null)==WhisperModelSpec.Fit.LOW_RAM)
        check(WhisperModelSpec.fit(m,m.minFreeRam,false,m.size+32*mib,null)==WhisperModelSpec.Fit.LOW_STORAGE)
        check(WhisperModelSpec.fit(m,m.minFreeRam,false,m.size+32*mib+1,null)==WhisperModelSpec.Fit.READY)
        check(WhisperModelSpec.fit(m,m.minFreeRam,false,0L,m.id)==WhisperModelSpec.Fit.READY)
    }
    println("PASS:''',1)
test.write_text(t)
# Direct Whisper download, sharing the same checked activation as local import.
p=src/'WhisperLocal.kt';s=p.read_text()
a=s.index('            val spec=WhisperModelSpec.bySize(tmp.length())')
b=s.index('    fun transcribe(',a)
s=s[:a]+'''            return activate(c,tmp)
        }finally{tmp.delete()}
    }
    private fun activate(c:Context,tmp:File):String{
        val spec=WhisperModelSpec.bySize(tmp.length())?:error("Неподдерживаемый файл: выберите модель Whisper из каталога")
        require(VerifiedDownload.matches(tmp,spec.sha)){"SHA-256 не совпадает"};checkMemory(c,spec)
        val h=open(tmp.absolutePath);check(h!=0L){"Не удалось загрузить Whisper"};close(h);check(!Thread.currentThread().isInterrupted)
        java.nio.file.Files.move(tmp.toPath(),model(c).toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE,java.nio.file.StandardCopyOption.REPLACE_EXISTING)
        return spec.id
    }
    fun download(c:Context,spec:WhisperModelSpec.Model,progress:(Int)->Unit):String{
        require(available){"Whisper не включён в сборку"};require(spec in WhisperModelSpec.models);checkMemory(c,spec)
        require(c.filesDir.usableSpace>spec.size+32L*1024*1024){"Недостаточно места для модели"}
        val tmp=File(c.filesDir,"whisper-download-"+java.util.UUID.randomUUID()+".bin")
        try{WhisperDownload.fetch(spec,tmp,progress);return activate(c,tmp)}finally{tmp.delete()}
    }
'''+s[b:]
p.write_text(s)
# Give larger Whisper models a bounded beam search when there is additional free memory.
replace("WhisperLocal.kt","private external fun recognize(handle:Long,pcm:FloatArray,language:String,threads:Int):ByteArray?","private external fun recognize(handle:Long,pcm:FloatArray,language:String,threads:Int,beam:Int,russianPrompt:Boolean,noTemperatureFallback:Boolean):ByteArray?")
replace("WhisperLocal.kt","handle=open(model(c).absolutePath);check(handle!=0L)","checkMemory(c,spec);val memory=android.app.ActivityManager.MemoryInfo();(c.getSystemService(Context.ACTIVITY_SERVICE) as android.app.ActivityManager).getMemoryInfo(memory);val beam=profile?.beam?:spec.beamSize(memory.availMem,memory.lowMemory,language);if(profile!=null)require(!memory.lowMemory&&memory.availMem>=spec.minFreeRam+(if(beam==5)1024L else if(beam==3)512L else 0L)*1024*1024);status(if(beam>1)\"Whisper · точный поиск\" else \"Whisper · обычный поиск\");handle=open(model(c).absolutePath);check(handle!=0L)")
replace("WhisperLocal.kt","availableProcessors().coerceIn(1,4))?:error","availableProcessors().coerceIn(1,4),beam,language==\"ru\"&&(profile?.russianPrompt?:spec.russianPrompt(language)),(profile?.noTemperatureFallback?:spec.fixedTemperature(language,stem!=null)))?:error")
# Keep native speech transients for the small Russian models, without changing
# English or the heavy Russian path that passed QA30. Separate vocal stems
# retain their existing conditioning.
replace("WhisperLocal.kt","source.inputStream().buffered(65536).use{input->SubtitleCore.mono16k","val preserveInput=profile?.rawInput?:spec.preserveInput(language,stem!=null);source.inputStream().buffered(65536).use{input->SubtitleCore.mono16k")
replace("WhisperLocal.kt","block[n++]=filter.sample(it)/32768f","block[n++]=if(preserveInput)it.toFloat()/32768f else filter.sample(it)/32768f")
replace("WhisperLocal.kt","recognize(handle,prepared,language","recognize(handle,WhisperModelSpec.emphasizeSpeech(prepared,profile?.speechEmphasis==true),language")
# Direct native-rate mono WAV avoids the generic 44.1 kHz stereo conversion.
replace("WhisperLocal.kt",'''try{if(tmp!=null){status("Декодирование…");StemEngine.decode(c,uri,tmp)};val source=tmp?:File(stem!!.dir,"3.pcm");require(source.length() in 4..(900L*44100*4)&&source.length()%4==0L);''','''try{var direct=false;if(tmp!=null){status("Декодирование…");direct=profile?.directPcm==true&&(c.contentResolver.openInputStream(uri)?.buffered(65536)?.use{WhisperPcmWave.copyMono16k(it,tmp)}?:false);if(direct)status("Whisper · PCM 16 кГц") else StemEngine.decode(c,uri,tmp)};val source=tmp?:File(stem!!.dir,"3.pcm");if(direct)require(source.length() in 2..(900L*16000*2)&&source.length()%2==0L) else require(source.length() in 4..(900L*44100*4)&&source.length()%4==0L);''')
replace("WhisperLocal.kt",'''source.inputStream().buffered(65536).use{input->SubtitleCore.mono16k(input,adaptive=true){block[n++]=if(preserveInput)it.toFloat()/32768f else filter.sample(it)/32768f;fresh++;if(n==block.size)flush(true)}}''','''fun accept(sample:Short){block[n++]=if(preserveInput)sample.toFloat()/32768f else filter.sample(sample)/32768f;fresh++;if(n==block.size)flush(true)}
            source.inputStream().buffered(65536).use{input->if(direct)WhisperPcmWave.emitMono16k(input,source.length(),::accept) else SubtitleCore.mono16k(input,adaptive=true,emit=::accept)}''')
# Diagnostic-only profile override: production always uses measured default.
replace("WhisperLocal.kt","    fun transcribe(c:Context,uri:Uri,stem:StemEngine.Bundle?,language:String,status:(String)->Unit):String{",'''    fun transcribe(c:Context,uri:Uri,stem:StemEngine.Bundle?,language:String,status:(String)->Unit):String=transcribeProfile(c,uri,stem,language,null,status=status)
    internal fun transcribeProfile(c:Context,uri:Uri,stem:StemEngine.Bundle?,language:String,profile:WhisperModelSpec.DecodeProfile?,status:(String)->Unit):String=transcribeFile(c,uri,stem,language,profile,model(c),status)
    private fun transcribeFile(c:Context,uri:Uri,stem:StemEngine.Bundle?,language:String,profile:WhisperModelSpec.DecodeProfile?,weights:File,status:(String)->Unit):String{
        if(profile!=null)require((c.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0&&stem==null){"Диагностика доступна только в отладочной сборке"}
''')
# A quality retry uses a private temporary verified model; the active file is untouched.
replace("WhisperLocal.kt","val spec=installed(c)?:error(\"Установите Whisper\")","val spec=WhisperModelSpec.bySize(weights.length())?:error(\"Установите Whisper\")")
replace("WhisperLocal.kt","handle=open(model(c).absolutePath);check(handle!=0L)","handle=open(weights.absolutePath);check(handle!=0L)")
p=src/'WhisperLocal.kt';s=p.read_text()
anchor='    private fun transcribeFile('
assert s.count(anchor)==1
s=s.replace(anchor,'''    fun transcribeQuality(c:Context,uri:Uri,stem:StemEngine.Bundle?,spec:WhisperModelSpec.Model,status:(String)->Unit):String{
        require(available&&spec in WhisperModelSpec.models&&!spec.weakRussian)
        val current=installed(c)?:error("Установите Whisper")
        require(current.weakRussian)
        checkMemory(c,spec)
        require(c.filesDir.usableSpace>spec.size+32L*1024*1024){"Недостаточно места для временной модели"}
        val tmp=File(c.filesDir,"whisper-quality-"+java.util.UUID.randomUUID()+".bin")
        try{
            status("Загрузка "+spec.id)
            WhisperDownload.fetch(spec,tmp){status("Whisper "+spec.id+": "+it+"%")}
            check(tmp.length()==spec.size&&VerifiedDownload.matches(tmp,spec.sha)){"SHA-256 не совпадает"}
            check(!Thread.currentThread().isInterrupted)
            return transcribeFile(c,uri,stem,"ru",null,tmp,status)
        }finally{tmp.delete()}
    }
'''+anchor)
p.write_text(s)
bridge=Path(sys.argv[1])/'native/whisper/bridge.cpp'
s=bridge.read_text()
def native(a,b):
 global s
 assert s.count(a)==1,("Whisper JNI",a[:80],s.count(a))
 s=s.replace(a,b)
native('starts.size()<2||starts.size()>200','starts.empty()||starts.size()>200')
native('jstring language,jint threads){','jstring language,jint threads,jint beam,jboolean russianPrompt,jboolean noTemperatureFallback){')
native('auto p=whisper_full_default_params(WHISPER_SAMPLING_GREEDY);','const int width=std::clamp(int(beam),1,5);const bool accurate=width>1;auto p=whisper_full_default_params(accurate?WHISPER_SAMPLING_BEAM_SEARCH:WHISPER_SAMPLING_GREEDY);if(accurate){p.beam_search.beam_size=width;p.greedy.best_of=width;} if(russianPrompt){p.initial_prompt="Русская речь. Кириллица.";} if(noTemperatureFallback){p.temperature_inc=0.0f;}')
bridge.write_text(s)
p=src/'MainActivity.kt';s=p.read_text()
a=s.index('    private fun whisperModelDialog(){')
b=s.index('    private fun recognizeWhisper(',a)
s=s[:a]+'''    private fun whisperModelDialog(){
        if(stemBusy)return
        if(!WhisperLocal.available){toast("Whisper не включён в сборку");return}
        val active=WhisperLocal.installed(this)?.title?:"не установлена"
        val models=WhisperModelSpec.models
        android.app.AlertDialog.Builder(this).setTitle("Распознавание вокала · Whisper").setItems(models.map{it.title+" · "+it.description}.toTypedArray()){_,i->
            val spec=models[i]
            android.app.AlertDialog.Builder(this).setTitle(spec.title).setMessage("Текущая модель: $active.\\n${spec.description}\\nПорог свободной ОЗУ: ${spec.minFreeRam/1048576} МиБ (ориентир, не измеренный пик).\\nЗагрузка с проверкой размера, SHA-256 и запуска. Аудио остаётся на устройстве. Точность на пении не гарантирована.").setNegativeButton("Отмена",null).setPositiveButton("Скачать"){_,_->stemWork("Загрузка Whisper…",{WhisperLocal.download(this,spec){updateWork("Whisper: $it%")}}){id->toast("Whisper $id установлен");render()}}.show()
        }.setNeutralButton("Импорт файла"){_,_->whisperPicker.launch(arrayOf("*/*"))}.setNegativeButton("Закрыть",null).show()
    }
'''+s[b:]
p.write_text(s)
print("PASS: direct pinned Whisper download, FP32 AST candidate and Demucs memory preflight")
