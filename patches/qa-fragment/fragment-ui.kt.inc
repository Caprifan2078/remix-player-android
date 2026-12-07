    private fun fragmentSearch(initial:String="") {
        val dialog=android.app.Dialog(this)
        val panel=lyricSearchPanel()
        panel.addView(label("Поиск по словам песни",21,Color.WHITE,true))
        val phrase=EditText(this).apply {
            setText(initial);setSelection(text.length)
            hint="Введите строку, которую помните"
            setSingleLine()
            filters=arrayOf(android.text.InputFilter.LengthFilter(200))
            setTextColor(Color.WHITE);setHintTextColor(muted)
            imeOptions=android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH
        }
        panel.addView(phrase)
        val results=column()
        val state=label("В Brave Search отправится только введённая строка.",13,muted)
        val worker=Executors.newSingleThreadExecutor()
        var job:java.util.concurrent.Future<*>?=null
        var generation=0
        phrase.addTextChangedListener(object:TextWatcher{
            override fun beforeTextChanged(s:CharSequence?,start:Int,count:Int,after:Int){}
            override fun afterTextChanged(s:Editable?){}
            override fun onTextChanged(s:CharSequence?,start:Int,before:Int,count:Int){
                generation++;job?.cancel(true);results.removeAllViews()
                state.text="В Brave Search отправится только введённая строка."
            }
        })
        fun search(){
            val input=phrase.text.toString()
            val url=runCatching{FragmentSearch.url(input)}.getOrNull()
            if(url==null){phrase.error="Введите хотя бы три символа и букву";return}
            val request=++generation
            job?.cancel(true);results.removeAllViews()
            state.text="Ищем страницы…"
            job=worker.submit {
                val response=runCatching{FragmentSearch.search(input)}
                runOnUiThread {
                    if(isDestroyed||!dialog.isShowing||generation!=request)return@runOnUiThread
                    val hits=response.getOrNull().orEmpty()
                    state.text=when {
                        response.exceptionOrNull() is FragmentSearch.RateLimited->"Brave временно ограничил запросы. Откройте ту же фразу в Яндексе или повторите позже."
                        response.isFailure->"Поиск сейчас недоступен. Повторите запрос или откройте его в браузере."
                        hits.isEmpty()->"Ссылок в ответе нет. Уточните фразу или проверьте выдачу в браузере."
                        else->"Найдено страниц: "+hits.size
                    }
                    hits.forEach{hit->results.addView(btn(listOf(hit.title,hit.site).filter{it.isNotBlank()}.joinToString("\n")){openSearchPage(hit.url)})}
                    results.addView(btn("Искать эту фразу в Яндексе"){openSearchPage(FragmentSearch.url(input,yandex=true))})
                    results.addView(btn("Открыть этот запрос в браузере"){openSearchPage(url)})
                }
            }
        }
        panel.addView(btn("Искать по фрагменту"){search()})
        phrase.setOnEditorActionListener { _,action,_->if(action==android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH){search();true}else false }
        val track=current()
        if(track!=null&&!MixerSession.active){
            panel.addView(btn("Взять слова из 10 секунд песни"){
                if(stemBusy||current()?.uri!=track.uri){toast("Сначала выберите песню и завершите обработку");return@btn}
                if(!WhisperLocal.available||WhisperLocal.installed(this)==null){dialog.dismiss();whisperModelDialog();return@btn}
                val start=(controller?.currentPosition?:0L).coerceIn(0,86400000L)
                dialog.dismiss()
                stemWork("Распознаём 10 секунд на устройстве…",{
                    val wav=OnlineAudioRecognition.extractClip(this,Uri.parse(track.uri),start)
                    val clip=java.io.File.createTempFile("lyric-fragment-",".wav",cacheDir)
                    try{
                        clip.writeBytes(wav)
                        val raw=WhisperLocal.transcribe(this,Uri.fromFile(clip),null,"auto"){updateWork(it)}
                        Lrc.parse(raw).joinToString(" "){WordLyrics.parse(it).text}.trim().take(200)
                    }finally{wav.fill(0);clip.delete()}
                }){words->
                    if(current()?.uri==track.uri){
                        if(words.isBlank())toast("Слова не распознаны. Введите фразу вручную.")
                        fragmentSearch(words)
                    }
                }
            })
        }
        panel.addView(state);panel.addView(results)
        dialog.setOnDismissListener{generation++;job?.cancel(true);worker.shutdownNow()}
        showLyricPanel(dialog,panel)
    }

    private fun editSavedTranslation(t:Track,raw:String,rows:List<String>){
        val field=EditText(this).apply{
            setText(rows.joinToString("\n"));minLines=4;maxLines=12
            gravity=Gravity.TOP
            filters=arrayOf(android.text.InputFilter.LengthFilter(502000))
        }
        val dialog=android.app.AlertDialog.Builder(this,R.style.RemixAlert)
            .setTitle("Исправить перевод").setMessage("Сохраните порядок строк. У каждой строки оригинала останется прежнее время.")
            .setView(field).setNegativeButton("Отмена",null).setPositiveButton("Сохранить",null).create()
        dialog.setOnShowListener{dialog.getButton(-1).setOnClickListener{
            val edited=field.text.toString().lines()
            if(!PortableSettings.validateTranslation(raw,edited)){field.error="Нужно строк: "+rows.size;return@setOnClickListener}
            if(libraryIndex.get(t.uri)?.let{rawLyrics(it)}!=raw||translated(t,raw)!=rows){
                dialog.dismiss();toast("Текст или перевод изменился");return@setOnClickListener
            }
            getSharedPreferences("translations",MODE_PRIVATE).edit().putString(translationKey(t,raw),JSONArray(edited).toString()).apply()
            dialog.dismiss();render()
        }}
        dialog.show()
    }
