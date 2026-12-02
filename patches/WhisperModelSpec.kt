package app.remix.player

/** Pinned multilingual GGML artifacts. Memory thresholds are conservative heuristics, not benchmarks. */
object WhisperModelSpec {
    data class Model(val id:String,val size:Long,val sha:String,val minFreeRam:Long,val revision:String="main"){
        /** Conservative extra memory margins; not a measured peak. */
        fun beamSize(available:Long,lowMemory:Boolean,language:String="en"):Int {
            if(lowMemory||available<minFreeRam)return 1
            val extra=available-minFreeRam
            // QA32 improved only full Small. Retain its explicit Russian path;
            // restore QA30 for Tiny, both Base variants, Small Q5 and auto detection.
            if(language=="ru"&&id=="small"&&extra>=1024L*1024*1024)return 5
            return if(id!="tiny"&&extra>=512L*1024*1024)3 else 1
        }
        // Experimental language-only prompt. No reference transcript or song metadata.
        fun russianPrompt(language:String)=language=="ru"&&id in listOf("tiny","base")
        fun preserveInput(language:String,hasStem:Boolean)=language=="ru"&&!hasStem&&id=="small"
        // QA36: full Base alone improved on the original phrase, with no regression on the holdout.
        fun fixedTemperature(language:String,hasStem:Boolean)=language=="ru"&&!hasStem&&id=="base"
        val weakRussian get()=id in listOf("tiny","base-q5_1","base")
        val russianAdvice get()=when(id){
            "tiny"->"QA91: не прошла порог качества русского. Только черновик"
            "base-q5_1"->"QA91: не прошла порог качества русского. Только черновик"
            "base"->"QA91: 3 правки из 7 слов RU. Только черновик"
            "small-q5_1"->"QA91: 3 правки из 7 слов RU; PSS около 624 МиБ. На четырёх нерусских песнях WER 43% (оригинал)"
            "small"->"QA91: 2 правки из 7 слов RU; PSS около 948 МиБ. Пение не проверено"
            "medium-q5_0"->"QA91: 1 правка из 7 слов RU; PSS около 1265 МиБ. На четырёх нерусских песнях WER 31% (оригинал)"
            "large-v3-turbo-q5_0"->"QA91: 0 правок из 7 слов RU; PSS около 1061 МиБ, 273 с на эмуляторе. QA95: WER 28–34% на ускоренных/замедленных нерусских песнях; 74% на оригиналах"
            "large-v3-q5_0"->"QA91: 0 правок из 7 слов RU; PSS около 2107 МиБ, 316 с на эмуляторе. Пение не проверено"
            else->"Точность русского не измерена"
        }
        val description get()=when(id){
            "tiny"->"Быстрая проверка · на пении часто пропускает слова"
            "base-q5_1"->"Экономная Base · сжатые веса"
            "base"->"Полная Base · простые записи"
            "small-q5_1"->"Баланс · сжатая Small"
            "small"->"Полная Small · точнее на обычной речи, чем Base"
            "medium-q5_0"->"Мощнее Small · медленная обработка"
            "large-v3-turbo-q5_0"->"Сильный результат на короткой русской речи; пение зависит от записи"
            "large-v3-q5_0"->"Тяжёлый режим · максимальный потенциал, без гарантии на пении"
            else->"Многоязычная модель"
        }
        val source get()="https://huggingface.co/ggerganov/whisper.cpp/blob/$revision/ggml-$id.bin"
        val title get()="Whisper $id · ${size/1_000_000} МБ"
    }
    val models=listOf(
        Model("tiny",77691713L,"be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21",512L*1024*1024),
        Model("base-q5_1",59707625L,"422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898",768L*1024*1024,"f281eb45af861ab5e5297d23694b7d46e090c02c"),
        Model("base",147951465L,"60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe",768L*1024*1024),
        Model("small-q5_1",190085487L,"ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb",1536L*1024*1024,"c521a4b02f422512d734391fdf08bb08c0862f68"),
        Model("small",487601967L,"1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b",1536L*1024*1024),
        Model("medium-q5_0",539212467L,"19fea4b380c3a618ec4723c3eef2eb785ffba0d0538cf43f8f235e7b3b34220f",2560L*1024*1024,"0b364b566045a405be7225ee1e415a073e04da77"),
        Model("large-v3-turbo-q5_0",574041195L,"394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2",3072L*1024*1024,"0b364b566045a405be7225ee1e415a073e04da77"),
        Model("large-v3-q5_0",1081140203L,"d75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1",4096L*1024*1024,"fb5ed9369c26eaf08392504d8446da431e0fffb9")
    )
    data class DecodeProfile(val beam:Int,val rawInput:Boolean,val russianPrompt:Boolean=false,val noTemperatureFallback:Boolean=false,val speechEmphasis:Boolean=false,val directPcm:Boolean=false){
        init{require(beam in listOf(1,3,5))}
    }
    /** Experimental, length-preserving mild high-frequency emphasis. Disabled is identity. */
    fun emphasizeSpeech(input:FloatArray,enabled:Boolean):FloatArray {
        if(!enabled)return input
        check(!Thread.currentThread().isInterrupted){"Отменено"}
        if(input.isEmpty())return input.copyOf()
        val out=FloatArray(input.size)
        var prev=input[0];var peak=0f
        for(i in input.indices){
            if(i%8192==0)check(!Thread.currentThread().isInterrupted){"Отменено"}
            val x=input[i];require(x.isFinite()&&kotlin.math.abs(x)<=1f)
            val y=x+0.35f*(x-prev);out[i]=y;peak=maxOf(peak,kotlin.math.abs(y));prev=x
        }
        if(peak>0.98f){val gain=0.98f/peak;for(i in out.indices){
            if(i%8192==0)check(!Thread.currentThread().isInterrupted){"Отменено"}
            out[i]*=gain
        }}
        check(!Thread.currentThread().isInterrupted){"Отменено"}
        return out
    }
    enum class Fit { READY, LOW_RAM, LOW_STORAGE }
    /** Evaluate the same temporary-file and free-memory limits as activation.
     * The currently installed model does not require a new download. */
    fun fit(model:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long,installedId:String?):Fit {
        if(lowMemory||availableRam<model.minFreeRam)return Fit.LOW_RAM
        if(model.id!=installedId&&freeStorage<=model.size+32L*1024*1024)return Fit.LOW_STORAGE
        return Fit.READY
    }
    private val russianOrder=listOf("large-v3-turbo-q5_0","medium-q5_0","large-v3-q5_0","small","small-q5_1","base","base-q5_1","tiny")
    fun recommend(availableRam:Long,lowMemory:Boolean,freeStorage:Long,installedId:String?):Model? =
        russianOrder.mapNotNull{id->models.firstOrNull{it.id==id}}.firstOrNull{fit(it,availableRam,lowMemory,freeStorage,installedId)==Fit.READY}
    /** Only a model that met the original Russian gate can be a quality retry.
     * Temporary weights do not replace the installed model. */
    fun qualityOptions(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long):List<Model> {
        if(!current.weakRussian)return emptyList()
        return russianOrder.mapNotNull{id->models.firstOrNull{it.id==id}}
            .filter{!it.weakRussian&&it.id!=current.id&&fit(it,availableRam,lowMemory,freeStorage,null)==Fit.READY}
    }
    /** Never advertise a failed Russian smoke model as a quality recommendation. */
    fun recommendRussian(availableRam:Long,lowMemory:Boolean,freeStorage:Long,installedId:String?):Model? =
        russianOrder.mapNotNull{id->models.firstOrNull{it.id==id}}.firstOrNull{!it.weakRussian&&fit(it,availableRam,lowMemory,freeStorage,installedId)==Fit.READY}
    fun qualityRetry(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long):Model? =
        qualityOptions(current,availableRam,lowMemory,freeStorage).firstOrNull()
    val maxBytes get()=models.maxOf{it.size}
    fun bySize(size:Long)=models.singleOrNull{it.size==size}
    fun matches(size:Long,sha:String)=bySize(size)?.sha?.equals(sha,true)==true
}
