    private fun fragmentSearch(initial:String="") {
        val dialog=android.app.Dialog(this)
        val panel=lyricSearchPanel()
        val header=row()
        header.addView(label("Поиск по словам",21,Color.WHITE,true),weight())
        header.addView(iconButton(R.drawable.remix_close,"Закрыть поиск"){dialog.dismiss()})
        panel.addView(header)
        val phrase=EditText(this).apply {
            setText(initial);setSelection(text.length)
            hint="Слова из песни"
            setSingleLine()
            filters=arrayOf(android.text.InputFilter.LengthFilter(200))
            setTextColor(Color.WHITE);setHintTextColor(muted)
            textSize=18f;minimumHeight=dp(52);setPadding(dp(16),dp(8),dp(16),dp(8))
            backgroundTintList=null
            background=android.graphics.drawable.StateListDrawable().apply{
                addState(intArrayOf(android.R.attr.state_focused),rounded(bg,14).apply{setStroke(dp(2),accent)})
                addState(intArrayOf(),rounded(bg,14))
            }
            imeOptions=android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH
        }
        panel.addView(phrase,LinearLayout.LayoutParams(-1,-2).apply{topMargin=dp(8);bottomMargin=dp(8)})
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
            (getSystemService(INPUT_METHOD_SERVICE) as android.view.inputmethod.InputMethodManager).hideSoftInputFromWindow(phrase.windowToken,0)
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
                    hits.forEach{hit->
                        val site=hit.site.ifBlank{android.net.Uri.parse(hit.url).host.orEmpty()}
                        val item=column().apply{
                            minimumHeight=dp(56);setPadding(dp(8),dp(8),dp(8),dp(8))
                            contentDescription=listOf(hit.title,site).filter{it.isNotBlank()}.joinToString(", ")
                            isFocusable=true;setOnClickListener{openSearchPage(hit.url)}
                            val ripple=android.util.TypedValue()
                            if(theme.resolveAttribute(android.R.attr.selectableItemBackground,ripple,true))setBackgroundResource(ripple.resourceId)
                        }
                        item.addView(label(hit.title,16,Color.WHITE,true).apply{setPadding(0,0,0,dp(2));importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO})
                        if(site.isNotBlank())item.addView(label(site,13,muted).apply{setPadding(0,0,0,0);importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO})
                        results.addView(item)
                    }
                    if(hits.isEmpty()){
                        results.addView(btn("Искать эту фразу в Яндексе"){openSearchPage(FragmentSearch.url(input,yandex=true))})
                        results.addView(btn("Открыть этот запрос в браузере"){openSearchPage(url)})
                    }else results.addView(btn("Другие варианты поиска…"){
                        sheet("Открыть в браузере",actions=listOf(
                            "Brave Search" to {openSearchPage(url)},
                            "Яндекс" to {openSearchPage(FragmentSearch.url(input,yandex=true))}
                        ))
                    })
                }
            }
        }
        panel.addView(btn("Искать по фрагменту"){search()}.apply{
            background=rounded(accent,12);setTextColor(bg);minimumHeight=dp(48)
        })
        phrase.setOnEditorActionListener { _,action,_->if(action==android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH){search();true}else false }
        val track=current()
        fun position():Long? {
            val p=controller?:return null
            return p.currentPosition.takeIf { track!=null && p.currentMediaItem?.mediaId==track.uri && current()?.uri==track.uri && !MixerSession.active }
        }
        if(track!=null&&!MixerSession.active){
            val cues=Lrc.parse(rawLyrics(track))
            fun currentPhrase():String? {
                val ms=position()?:return null
                val cue=cues.getOrNull(Lrc.current(cues,ms))?:return null
                return WordLyrics.parse(cue).text.trim().take(200).takeIf { it.isNotBlank() && ms-cue.ms in 0..10000L }
            }
            if(currentPhrase()!=null)panel.addView(btn("Вставить текущую строку субтитров"){
                val words=currentPhrase()
                if(words==null)toast("Сейчас нет строки для этой позиции")
                else {phrase.setText(words);phrase.setSelection(phrase.length())}
            })
            panel.addView(btn("Распознать 10 секунд"){
                if(stemBusy||current()?.uri!=track.uri){toast("Сначала выберите песню и завершите обработку");return@btn}
                if(!WhisperLocal.available||WhisperLocal.installed(this)==null){dialog.dismiss();whisperModelDialog();return@btn}
                val start=position()?.takeIf{it in 0..86400000L}?:return@btn toast("Дождитесь загрузки текущей песни")
                val language=TranscriptReuse.language(track.title,null)
                dialog.dismiss()
                stemWork("Распознаём 10 секунд на устройстве…",{
                    val wav=OnlineAudioRecognition.extractClip(this,Uri.parse(track.uri),start)
                    val clip=java.io.File.createTempFile("lyric-fragment-",".wav",cacheDir)
                    try{
                        clip.writeBytes(wav)
                        val raw=WhisperLocal.transcribe(this,Uri.fromFile(clip),null,language){updateWork(it)}
                        Lrc.parse(raw).joinToString(" "){WordLyrics.parse(it).text}.trim().take(200)
                    }finally{wav.fill(0);clip.delete()}
                }){words->
                    if(position()!=null){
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
