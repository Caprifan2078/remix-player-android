"""Keep the typed lyric-search query open through model selection and recognition."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def replace(old,new):
    global s
    assert s.count(old)==1,(old[:90],s.count(old))
    s=s.replace(old,new)
replace('private fun <T> stemWork(status:String,work:()->T,discard:(T)->Unit={},success:(T)->Unit){', 'private fun <T> stemWork(status:String,work:()->T,discard:(T)->Unit={},finished:()->Unit={},success:(T)->Unit){')
replace('workTicket=null;stemStatus="";if(!isDestroyed&&!isFinishing)render()', '''workTicket=null;stemStatus="";if(!isDestroyed&&!isFinishing){render();finished()}''')
replace('''        val track=current()
        val openedFor=currentSeekTarget()
        fun position():Long?''','''        var recognitionTicket:WorkGate.Ticket?=null
        val recognitionState=label("",13,muted).apply{visibility=View.GONE}
        val stopRecognition=btn("Отменить распознавание"){
            recognitionTicket?.let{workGate.cancel(it);recognitionState.text="Отмена…"}
        }.apply{visibility=View.GONE}
        val recognized=column()
        val track=current()
        val openedFor=currentSeekTarget()
        fun position():Long?''')
replace('''if(!WhisperLocal.available||WhisperLocal.installed(this)==null){dialog.dismiss();whisperModelDialog();return@btn}''','''if(!WhisperLocal.available||WhisperLocal.installed(this)==null){whisperModelDialog();return@btn}''')
replace('''                dialog.dismiss()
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
            })''','''                stemWork("Распознаём 10 секунд на устройстве…",{
                    val wav=OnlineAudioRecognition.extractClip(this,Uri.parse(track.uri),start)
                    var clip:java.io.File?=null
                    try{
                        val file=java.io.File.createTempFile("lyric-fragment-",".wav",cacheDir);clip=file
                        file.writeBytes(wav)
                        val raw=WhisperLocal.transcribe(this,Uri.fromFile(file),null,language){updateWork(it)}
                        Lrc.parse(raw).joinToString(" "){WordLyrics.parse(it).text}.trim().take(200)
                    }finally{wav.fill(0);clip?.delete()}
                },finished={
                    recognitionTicket=null
                    if(dialog.isShowing){recognitionState.visibility=View.GONE;stopRecognition.visibility=View.GONE}
                }){words->
                    if(dialog.isShowing&&position()!=null){
                        if(words.isBlank())toast("Слова не распознаны. Введите фразу вручную.")
                        else if(phrase.text.isBlank()){
                            phrase.setText(words);phrase.setSelection(phrase.length())
                            recognized.removeAllViews()
                        }else{
                            recognized.removeAllViews()
                            recognized.addView(label(words,15,Color.WHITE))
                            recognized.addView(btn("Вставить распознанные слова"){
                                phrase.setText(words);phrase.setSelection(phrase.length());recognized.removeAllViews()
                            })
                        }
                    }
                }
                recognitionTicket=workTicket
                if(recognitionTicket!=null){recognitionState.text="Распознаём на устройстве…";recognitionState.visibility=View.VISIBLE;stopRecognition.visibility=View.VISIBLE}
            })
            panel.addView(recognitionState);panel.addView(stopRecognition);panel.addView(recognized)''')
replace('''dialog.setOnDismissListener{generation++;job?.cancel(true);worker.shutdownNow()}''','''dialog.setOnDismissListener{generation++;job?.cancel(true);worker.shutdownNow();recognitionTicket?.let{workGate.cancel(it)}}''')
p.write_text(s)
