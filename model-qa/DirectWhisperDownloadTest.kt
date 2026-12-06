package app.remix.player
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.core.content.FileProvider
import org.junit.Test
import org.junit.Assert.*
import org.junit.runner.RunWith
import java.io.File
@RunWith(AndroidJUnit4::class)
class DirectWhisperDownloadTest {
    @Test fun downloadActivateAndTranscribeOnDevice(){benchmark("tiny")}
    @Test fun quantizedBaseSpeech(){benchmark("base-q5_1")}
    @Test fun turboSpeech(){benchmark("large-v3-turbo-q5_0")}
    @Test fun fullBaseSpeech(){benchmark("base")}
    @Test fun quantizedSmallSpeech(){benchmark("small-q5_1")}
    @Test fun fullSmallSpeech(){benchmark("small")}
    @Test fun quantizedMediumSpeech(){benchmark("medium-q5_0")}
    @Test fun fullLargeV3Speech(){benchmark("large-v3-q5_0")}
    private fun tokens(s:String)=Regex("[\\p{L}]+").findAll(s.lowercase(java.util.Locale.ROOT)).map{it.value}.toList()
    private fun edits(expected:List<String>,actual:List<String>):Int{
        var prior=IntArray(actual.size+1){it}
        for(i in expected.indices){
            val next=IntArray(actual.size+1);next[0]=i+1
            for(j in actual.indices)next[j+1]=minOf(prior[j+1]+1,next[j]+1,prior[j]+if(expected[i]==actual[j])0 else 1)
            prior=next
        }
        return prior.last()
    }
    /**
     * Opt-in, offline, real singing benchmark. On a dedicated debug test device,
     * install pinned Whisper and Demucs weights first; stage licensed, independently
     * annotated clips under files/mixes/qa-song/manifest.json via run-as.
     * Invoke this test explicitly with -e qaSongBenchmark true
     * -e qaSongModel <installed id> -e qaSongRoute mix|vocals.
     * Manifest is an array of {id, language, genre, audio, sha256, reference}.
     * Route must be chosen BEFORE seeing holdout scores. Never choose per-song
     * by reference WER. Repeat for every model and both Demucs configurations.
     * No fixtures or downloads are silently substituted. Report stays on device.
     */
    @Test fun realSingingMixVersusDemucs(){
        val args=InstrumentationRegistry.getArguments()
        org.junit.Assume.assumeTrue("Manual real-song benchmark requires licensed fixtures",args.getString("qaSongBenchmark")=="true")
        val c=InstrumentationRegistry.getInstrumentation().targetContext
        val id=args.getString("qaSongModel")?:error("Specify qaSongModel")
        val route=args.getString("qaSongRoute")?:error("Specify predeclared qaSongRoute")
        require(route in listOf("mix","vocals"))
        val spec=WhisperModelSpec.models.single{it.id==id}
        val weights=WhisperLocal.model(c)
        assertEquals(id,WhisperLocal.installed(c)?.id)
        assertTrue(VerifiedDownload.matches(weights,spec.sha))
        val separator=StemEngine.model(c)
        val demucs=ModelCatalog.entries.single{it.id==(args.getString("qaDemucsModel")?:error("Specify qaDemucsModel"))}
        require(demucs.id in listOf("htdemucs-fp16","htdemucs-6s-fp16"))
        assertTrue(VerifiedDownload.matches(separator,demucs.sha256!!))
        val folder=File(c.filesDir,"mixes/qa-song")
        val manifest=File(folder,"manifest.json")
        val output=File(c.filesDir,"qa-song-$id-"+demucs.id+"-$route.json")
        output.delete()
        assertTrue("Missing real singing manifest",manifest.isFile)
        val entries=org.json.JSONArray(manifest.readText())
        val rows=(0 until entries.length()).map{entries.getJSONObject(it)}
        require(rows.size>=6&&rows.map{it.getString("id")}.distinct().size==rows.size)
        require(rows.map{it.getString("sha256").lowercase(java.util.Locale.ROOT)}.distinct().size==rows.size)
        require(rows.all{it.getString("language") in listOf("ru","en")})
        for(lang in listOf("ru","en")){
            val subset=rows.filter{it.getString("language")==lang}
            require(subset.size>=3&&subset.map{it.getString("genre").lowercase(java.util.Locale.ROOT)}.distinct().size>=3)
        }
        val results=org.json.JSONArray()
        val report=org.json.JSONObject().put("model",id).put("modelSha256",spec.sha)
            .put("demucs",demucs.id).put("demucsSha256",demucs.sha256)
            .put("route",route).put("device",android.os.Build.MODEL)
            .put("sdk",android.os.Build.VERSION.SDK_INT).put("results",results)
        val totals=mutableMapOf("ru" to longArrayOf(0,0),"en" to longArrayOf(0,0))
        val worst=mutableMapOf("ru" to 0.0,"en" to 0.0)
        for(row in rows){
            val song=row.getString("id")
            require(song.matches(Regex("[A-Za-z0-9_-]{1,64}")))
            val lang=row.getString("language")
            val audio=File(folder,row.getString("audio")).canonicalFile
            require(audio.parentFile==folder.canonicalFile&&audio.isFile)
            require(VerifiedDownload.matches(audio,row.getString("sha256")))
            val expected=tokens(row.getString("reference"))
            require(expected.size>=30){"At least 30 independently annotated sung words per clip"}
            val uri=FileProvider.getUriForFile(c,"app.remix.player.files",audio)
            val raw=File(folder,"qa-song-decoded-"+java.util.UUID.randomUUID()+".pcm")
            var bundle:StemEngine.Bundle?=null
            try{
                val frames=StemEngine.decode(c,uri,raw)
                require(frames in 44100L*20..44100L*90){"Use 20-90 second clips"}
                val durationMs=frames*1000/44100
                val splitStart=android.os.SystemClock.elapsedRealtime()
                val stem=StemEngine.separateDecoded(c,uri,raw){println("SONG Demucs $song $it")}
                bundle=stem
                assertEquals(frames,stem.frames)
                assertEquals(if(demucs.id=="htdemucs-fp16")4 else 6,stem.count)
                assertTrue(StemEngine.matchesSource(stem,raw))
                val result=org.json.JSONObject().put("id",song).put("language",lang)
                    .put("genre",row.getString("genre")).put("audioSha256",row.getString("sha256"))
                    .put("words",expected.size).put("durationMs",durationMs)
                    .put("separationMs",android.os.SystemClock.elapsedRealtime()-splitStart)
                for(input in listOf("mix","vocals")){
                    val start=android.os.SystemClock.elapsedRealtime()
                    val lrc=WhisperLocal.transcribe(c,uri,if(input=="vocals")stem else null,lang){println("SONG Whisper $song $input $it")}
                    val elapsed=android.os.SystemClock.elapsedRealtime()-start
                    val parsed=Lrc.parse(lrc)
                    assertTrue("Invalid timestamps $song $input",parsed.all{it.ms in 0L..durationMs}&&parsed.zipWithNext().all{(a,b)->a.ms<=b.ms})
                    val recognized=tokens(parsed.joinToString(" "){WordLyrics.parse(it).text})
                    val errors=edits(expected,recognized)
                    val wer=errors.toDouble()/expected.size
                    result.put(input,org.json.JSONObject().put("edits",errors).put("wer",wer)
                        .put("inferenceMs",elapsed).put("transcript",recognized.joinToString(" ")))
                    if(input==route){
                        val total=totals.getValue(lang)
                        total[0]+=errors.toLong();total[1]+=expected.size.toLong()
                        worst[lang]=maxOf(worst.getValue(lang),wer)
                    }
                }
                results.put(result)
                output.writeText(report.toString(2))
            }finally{
                // Dedicated QA fixtures only. Do not delete installed models or user songs.
                bundle?.dir?.deleteRecursively()
                StemEngine.discardPending(c,uri)
                raw.delete()
            }
        }
        assertTrue(VerifiedDownload.matches(weights,spec.sha))
        assertTrue(VerifiedDownload.matches(separator,demucs.sha256!!))
        val summary=org.json.JSONObject()
        for(lang in listOf("ru","en")){
            val total=totals.getValue(lang)
            val wer=total[0].toDouble()/total[1]
            summary.put(lang,org.json.JSONObject().put("wer",wer).put("worstClipWer",worst.getValue(lang)))
        }
        report.put("summary",summary)
        output.writeText(report.toString(2))
        // Provisional music quality targets, additional to ALL existing speech gates.
        // This is not sufficient for release: independent holdout, timing, local-only
        // and physical-device manual acceptance remain mandatory.
        for(lang in listOf("ru","en")){
            val score=summary.getJSONObject(lang)
            assertTrue("Real singing $id $route $lang corpus WER > 25%",score.getDouble("wer")<=0.25)
            assertTrue("Real singing $id $route $lang worst clip WER > 40%",score.getDouble("worstClipWer")<=0.40)
        }
    }
    private fun benchmark(id:String){
        val c=InstrumentationRegistry.getInstrumentation().targetContext
        val spec=WhisperModelSpec.models.single{it.id==id}
        val model=WhisperLocal.model(c)
        val reports=listOf("en","ru").associateWith{lang->File(c.filesDir,if(lang=="en")"qa-whisper-$id.json" else "qa-whisper-$id-ru.json")}
        reports.values.forEach{it.delete()}
        assertFalse("Fixture must not contain predownloaded weights",model.exists())
        try{
            val progress=mutableListOf<Int>()
            val downloadStart=android.os.SystemClock.elapsedRealtime()
            val installed=WhisperLocal.download(c,spec){p->progress.add(p);if(p%10==0)println("Direct download: $p%")}
            val downloadMs=android.os.SystemClock.elapsedRealtime()-downloadStart
            assertEquals(id,installed);assertEquals(spec,WhisperLocal.installed(c))
            assertEquals(spec.size,model.length());assertTrue(VerifiedDownload.matches(model,spec.sha))
            assertTrue(progress.isNotEmpty()&&progress.last()==100&&progress.zipWithNext().all{it.first<=it.second})
            for(lang in listOf("en","ru")){
            val file=File(c.filesDir,if(lang=="en")"mixes/qa-whisper.wav" else "mixes/qa-whisper-ru.wav")
            assertTrue("Missing "+lang+" speech fixture",file.isFile)
            val report=reports.getValue(lang)
            val uri=FileProvider.getUriForFile(c,"app.remix.player.files",file)
            val am=c.getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager
            var peakPssKiB=0L
            var minAvailableRam=Long.MAX_VALUE
            var pssSamples=0
            fun sampleMemory(){
                val info=android.app.ActivityManager.MemoryInfo()
                am.getMemoryInfo(info)
                minAvailableRam=minOf(minAvailableRam,info.availMem)
                peakPssKiB=maxOf(peakPssKiB,android.os.Debug.getPss())
                pssSamples++
            }
            sampleMemory()
            val stop=java.util.concurrent.CountDownLatch(1)
            val samplingError=java.util.concurrent.atomic.AtomicReference<Throwable?>()
            val sampler=Thread({
                try{
                    while(!stop.await(500,java.util.concurrent.TimeUnit.MILLISECONDS))sampleMemory()
                }catch(e:Throwable){samplingError.set(e)}
            },"qa-whisper-memory")
            sampler.start()
            val start=android.os.SystemClock.elapsedRealtime()
            var inferenceMs=0L
            val text=try{
                WhisperLocal.transcribe(c,uri,null,lang){println(it)}
            }finally{
                inferenceMs=android.os.SystemClock.elapsedRealtime()-start
                stop.countDown();sampler.join()
            }
            samplingError.get()?.let{throw AssertionError("Memory sampling failed",it)}
            sampleMemory()
            assertTrue("Missing sampled process PSS",peakPssKiB>0&&pssSamples>=2)
            val parsed=Lrc.parse(text)
            assertTrue(parsed.isNotEmpty())
            assertTrue(parsed.all{it.ms>=0&&it.ms<20000}&&parsed.zipWithNext().all{(a,b)->a.ms<=b.ms})
            val expected=tokens(if(lang=="en")"The music is playing. Listen to the song today. This is a test." else "Музыка играет. Послушай песню сегодня. Это тест.")
            val actual=tokens(parsed.joinToString(" "){WordLyrics.parse(it).text})
            val errors=edits(expected,actual)
            val memory=android.app.ActivityManager.MemoryInfo()
            (c.getSystemService(android.content.Context.ACTIVITY_SERVICE) as android.app.ActivityManager).getMemoryInfo(memory)
            println("BENCHMARK Whisper $id modelBytes=${spec.size} downloadMs=$downloadMs inferenceMs=$inferenceMs words=${expected.size} edits=$errors WER=${errors.toDouble()/expected.size} availableRamAfter=${memory.availMem}")
            println("BENCHMARK transcript $id: "+actual.joinToString(" "))
            val result=org.json.JSONObject().put("id",id).put("language",lang).put("modelBytes",spec.size).put("downloadMs",downloadMs).put("inferenceMs",inferenceMs).put("words",expected.size).put("edits",errors).put("wer",errors.toDouble()/expected.size).put("availableRamAfter",memory.availMem).put("transcript",actual.joinToString(" ")).put("peakPssKiB",peakPssKiB).put("pssSamples",pssSamples).put("minAvailableRam",minAvailableRam)
            report.writeText(result.toString())
            }
            // Separate experiments: change only one variable at a time.
            // Do not choose production output using the known fixture transcript.
            if(id in listOf("tiny","base-q5_1","base","small-q5_1","small")){
                val target=File(c.filesDir,"qa-ablation-$id.json");target.delete()
                val uri=FileProvider.getUriForFile(c,"app.remix.player.files",File(c.filesDir,"mixes/qa-whisper-ru.wav"))
                val expected=tokens("Музыка играет. Послушай песню сегодня. Это тест.")
                val legacy=if(id=="tiny")1 else 3
                val rows=org.json.JSONArray()
                for((name,profile) in listOf(
                    "filtered-wide" to WhisperModelSpec.DecodeProfile(5,false),
                    "raw-legacy" to WhisperModelSpec.DecodeProfile(legacy,true)
                )){
                    val start=android.os.SystemClock.elapsedRealtime()
                    val row=org.json.JSONObject().put("profile",name).put("beam",profile.beam).put("rawInput",profile.rawInput)
                    try{
                        val raw=WhisperLocal.transcribeProfile(c,uri,null,"ru",profile){println(it)}
                        val parsed=Lrc.parse(raw)
                        assertTrue(parsed.isNotEmpty()&&parsed.all{it.ms in 0L..19999L})
                        val actual=tokens(parsed.joinToString(" "){WordLyrics.parse(it).text})
                        val errors=edits(expected,actual)
                        row.put("transcript",actual.joinToString(" ")).put("edits",errors).put("wer",errors.toDouble()/expected.size)
                    }catch(e:Exception){
                        row.put("error",e.message?:"diagnostic inference failed")
                    }
                    row.put("inferenceMs",android.os.SystemClock.elapsedRealtime()-start)
                    rows.put(row)
                    target.writeText(org.json.JSONObject().put("id",id).put("language","ru").put("experiments",rows).toString())
                }
            }
            if(id in listOf("tiny","base-q5_1","base")){
                val target=File(c.filesDir,"qa-holdout-$id.json");target.delete()
                val file=File(c.filesDir,"mixes/qa-whisper-ru-holdout.wav")
                assertTrue(file.isFile)
                val uri=FileProvider.getUriForFile(c,"app.remix.player.files",file)
                val expected=tokens("Утром за окном светит солнце. Мы идём гулять в парк.")
                val legacy=if(id=="tiny")1 else 3
                val rows=org.json.JSONArray()
                for(prompt in listOf(false,true)){
                    val start=android.os.SystemClock.elapsedRealtime()
                    val profile=WhisperModelSpec.DecodeProfile(legacy,false,prompt)
                    val row=org.json.JSONObject().put("prompt",prompt).put("beam",legacy)
                    val result=WhisperLocal.transcribeProfile(c,uri,null,"ru",profile){println(it)}
                    val parsed=Lrc.parse(result)
                    assertTrue(parsed.isNotEmpty()&&parsed.all{it.ms in 0L..19999L})
                    val actual=tokens(parsed.joinToString(" "){WordLyrics.parse(it).text})
                    val errors=edits(expected,actual)
                    row.put("transcript",actual.joinToString(" ")).put("edits",errors).put("wer",errors.toDouble()/expected.size)
                    row.put("inferenceMs",android.os.SystemClock.elapsedRealtime()-start)
                    rows.put(row)
                }
                target.writeText(org.json.JSONObject().put("id",id).put("language","ru").put("productionPrompt",spec.russianPrompt("ru")).put("experiments",rows).toString())
            }
            // QA36: paired diagnostic only; never select output by reference words.
            // Compare the identical decoder profile with and without temperature fallback
            // on both the original phrase and independent holdout.
            if(spec.weakRussian){
                val target=File(c.filesDir,"qa-temperature-$id.json");target.delete()
                val rows=org.json.JSONArray()
                val beam=if(id=="tiny")1 else 3
                for((fixture,reference) in listOf(
                    "qa-whisper-ru.wav" to "Музыка играет. Послушай песню сегодня. Это тест.",
                    "qa-whisper-ru-holdout.wav" to "Утром за окном светит солнце. Мы идём гулять в парк."
                )){
                    val uri=FileProvider.getUriForFile(c,"app.remix.player.files",File(c.filesDir,"mixes/$fixture"))
                    val expected=tokens(reference)
                    for(disabled in listOf(false,true)){
                        val start=android.os.SystemClock.elapsedRealtime()
                        val profile=WhisperModelSpec.DecodeProfile(beam,spec.preserveInput("ru",false),spec.russianPrompt("ru"),disabled)
                        val result=WhisperLocal.transcribeProfile(c,uri,null,"ru",profile){println(it)}
                        val parsed=Lrc.parse(result)
                        assertTrue(parsed.isNotEmpty()&&parsed.all{it.ms in 0L..19999L}&&parsed.zipWithNext().all{(a,b)->a.ms<=b.ms})
                        val actual=tokens(parsed.joinToString(" "){WordLyrics.parse(it).text})
                        val errors=edits(expected,actual)
                        rows.put(org.json.JSONObject().put("fixture",fixture).put("disabled",disabled).put("beam",beam)
                            .put("transcript",actual.joinToString(" ")).put("edits",errors).put("wer",errors.toDouble()/expected.size)
                            .put("inferenceMs",android.os.SystemClock.elapsedRealtime()-start))
                        target.writeText(org.json.JSONObject().put("id",id).put("experiments",rows).toString())
                    }
                }
            }
            // QA37: paired high-frequency emphasis on the same original and holdout.
            // The normal decoder remains unchanged except the measured full-Base profile.
            if(spec.weakRussian){
                val target=File(c.filesDir,"qa-emphasis-$id.json");target.delete()
                val rows=org.json.JSONArray()
                val beam=if(id=="tiny")1 else 3
                val fixed=spec.fixedTemperature("ru",false)
                for((fixture,reference) in listOf(
                    "qa-whisper-ru.wav" to "Музыка играет. Послушай песню сегодня. Это тест.",
                    "qa-whisper-ru-holdout.wav" to "Утром за окном светит солнце. Мы идём гулять в парк."
                )){
                    val uri=FileProvider.getUriForFile(c,"app.remix.player.files",File(c.filesDir,"mixes/$fixture"))
                    val expected=tokens(reference)
                    for(enabled in listOf(false,true)){
                        val start=android.os.SystemClock.elapsedRealtime()
                        val profile=WhisperModelSpec.DecodeProfile(beam,spec.preserveInput("ru",false),spec.russianPrompt("ru"),fixed,enabled)
                        val result=WhisperLocal.transcribeProfile(c,uri,null,"ru",profile){println(it)}
                        val parsed=Lrc.parse(result)
                        assertTrue(parsed.isNotEmpty()&&parsed.all{it.ms in 0L..19999L}&&parsed.zipWithNext().all{(a,b)->a.ms<=b.ms})
                        val actual=tokens(parsed.joinToString(" "){WordLyrics.parse(it).text})
                        val errors=edits(expected,actual)
                        rows.put(org.json.JSONObject().put("fixture",fixture).put("enabled",enabled).put("beam",beam)
                            .put("transcript",actual.joinToString(" ")).put("edits",errors).put("wer",errors.toDouble()/expected.size)
                            .put("inferenceMs",android.os.SystemClock.elapsedRealtime()-start))
                        target.writeText(org.json.JSONObject().put("id",id).put("fixedTemperature",fixed).put("experiments",rows).toString())
                    }
                }
            }
            // QA38: compare the same synthetic source via generic decode and direct 16 kHz PCM.
            // Existing accuracy gates still use the original WAV files.
            if(spec.weakRussian){
                val target=File(c.filesDir,"qa-direct-pcm-$id.json");target.delete()
                val rows=org.json.JSONArray()
                val beam=if(id=="tiny")1 else 3
                for((fixture,reference) in listOf(
                    "qa-whisper-ru.wav" to "Музыка играет. Послушай песню сегодня. Это тест.",
                    "qa-whisper-ru-holdout.wav" to "Утром за окном светит солнце. Мы идём гулять в парк."
                )){
                    val expected=tokens(reference)
                    for(direct in listOf(false,true)){
                        val name=if(direct)fixture.removeSuffix(".wav")+"-16k.wav" else fixture
                        val file=File(c.filesDir,"mixes/$name");assertTrue(file.isFile)
                        val uri=FileProvider.getUriForFile(c,"app.remix.player.files",file)
                        var directSeen=false
                        val start=android.os.SystemClock.elapsedRealtime()
                        val profile=WhisperModelSpec.DecodeProfile(beam,spec.preserveInput("ru",false),spec.russianPrompt("ru"),spec.fixedTemperature("ru",false),directPcm=direct)
                        val result=WhisperLocal.transcribeProfile(c,uri,null,"ru",profile){if(it=="Whisper · PCM 16 кГц")directSeen=true;println(it)}
                        assertEquals("Unexpected audio pipeline: $name",direct,directSeen)
                        val parsed=Lrc.parse(result)
                        assertTrue(parsed.isNotEmpty()&&parsed.all{it.ms in 0L..19999L}&&parsed.zipWithNext().all{(a,b)->a.ms<=b.ms})
                        val actual=tokens(parsed.joinToString(" "){WordLyrics.parse(it).text})
                        val errors=edits(expected,actual)
                        rows.put(org.json.JSONObject().put("fixture",fixture).put("direct",direct).put("directSeen",directSeen).put("beam",beam)
                            .put("transcript",actual.joinToString(" ")).put("edits",errors).put("wer",errors.toDouble()/expected.size)
                            .put("inferenceMs",android.os.SystemClock.elapsedRealtime()-start))
                        target.writeText(org.json.JSONObject().put("id",id).put("experiments",rows).toString())
                    }
                }
            }
            // QA49: independently check upstream plain/beam-5 candidate on the Android JNI path.
            // Both profiles consume identical pinned 16 kHz PCM; preserve default and all existing gates.
            if(id=="tiny"||id=="base-q5_1"){
                val target=File(c.filesDir,"qa-recovery-$id.json")
                target.delete()
                val rows=org.json.JSONArray()
                for((fixture,reference) in listOf(
                    "qa-whisper-ru-16k.wav" to "Музыка играет. Послушай песню сегодня. Это тест.",
                    "qa-whisper-ru-holdout-16k.wav" to "Утром за окном светит солнце. Мы идём гулять в парк.",
                    "qa-whisper-ru-validation-a-16k.wav" to "Вечером друзья встретились возле дома и долго разговаривали.",
                    "qa-whisper-ru-validation-b-16k.wav" to "На станции объявили прибытие поезда с большим опозданием."
                )){
                    val file=File(c.filesDir,"mixes/$fixture")
                    assertTrue("Missing recovery fixture: $fixture",file.isFile)
                    val uri=FileProvider.getUriForFile(c,"app.remix.player.files",file)
                    val expected=tokens(reference)
                    for(beam in listOf(1,5)){
                        val start=android.os.SystemClock.elapsedRealtime()
                        val profile=WhisperModelSpec.DecodeProfile(beam,true,false,true,directPcm=true)
                        var seen=false
                        val raw=try{WhisperLocal.transcribeProfile(c,uri,null,"ru",profile){if(it=="Whisper · PCM 16 кГц")seen=true}}catch(e:IllegalArgumentException){
                            if(e.message=="Whisper не нашёл текст")"" else throw e
                        }
                        assertTrue("Direct PCM path not used",seen)
                        val parsed=Lrc.parse(raw)
                        assertTrue(parsed.all{it.ms in 0L..19999L}&&parsed.zipWithNext().all{(a,b)->a.ms<=b.ms})
                        val actual=tokens(parsed.joinToString(" "){WordLyrics.parse(it).text})
                        val errors=edits(expected,actual)
                        rows.put(org.json.JSONObject().put("fixture",fixture).put("beam",beam).put("transcript",actual.joinToString(" "))
                            .put("edits",errors).put("words",expected.size).put("empty",actual.isEmpty()).put("inferenceMs",android.os.SystemClock.elapsedRealtime()-start))
                        target.writeText(org.json.JSONObject().put("id",id).put("productionChanged",false).put("experiments",rows).toString())
                    }
                }
            }
            if(spec.weakRussian){
                val retryOptions=WhisperModelSpec.musicOptions(spec,Long.MAX_VALUE,false,Long.MAX_VALUE)
                // Prefer Small Q5 when it is a different installed-model alternative.
                // When Small Q5 itself is installed, compare against Medium instead of
                // attempting to download the already-active model as its own retry.
                val retry=retryOptions.firstOrNull{it.id=="small-q5_1"}
                    ?:retryOptions.firstOrNull()
                    ?:error("No eligible temporary comparison model for ${spec.id}")
                check(retry.id!=spec.id)
                val file=File(c.filesDir,"mixes/qa-whisper-ru.wav")
                val uri=FileProvider.getUriForFile(c,"app.remix.player.files",file)
                fun verifyOriginal(){
                    assertEquals(id,WhisperLocal.installed(c)?.id)
                    assertTrue(VerifiedDownload.matches(model,spec.sha))
                    assertTrue(c.filesDir.listFiles().orEmpty().none{it.name.startsWith("whisper-quality-")})
                }
                verifyOriginal()
                var cancelled=false
                Thread.currentThread().interrupt()
                try{
                    WhisperLocal.transcribeQuality(c,uri,null,retry){}
                }catch(e:Exception){
                    cancelled=true
                }finally{Thread.interrupted()}
                assertTrue("Cancellation must stop quality retry",cancelled)
                verifyOriginal()
                val lrc=WhisperLocal.transcribeQuality(c,uri,null,retry){println(it)}
                val actual=tokens(Lrc.parse(lrc).joinToString(" "){WordLyrics.parse(it).text})
                val expected=tokens("Музыка играет. Послушай песню сегодня. Это тест.")
                val errors=edits(expected,actual)
                verifyOriginal()
                assertTrue("Quality retry exceeded original Russian accuracy gate: $errors",errors<=3)
                File(c.filesDir,"qa-quality-retry-$id.json").writeText(org.json.JSONObject()
                    .put("installed",id).put("retry",retry.id).put("edits",errors)
                    .put("transcript",actual.joinToString(" ")).put("cancelled",cancelled)
                    .put("originalSha256",spec.sha).toString())
                println("PASS TEMPORARY MODEL COMPARISON: ${retry.id} verified, original $id unchanged, temporary files removed after cancellation and completion")
            }
            println("PASS: Android downloaded publisher weights over HTTPS, verified SHA, activated native model, recognized fixture speech")
        }finally{model.delete()}
    }
}
