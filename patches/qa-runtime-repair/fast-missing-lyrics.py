from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def replace(old,new):
 global s
 assert s.count(old)==1,(old[:110],s.count(old))
 s=s.replace(old,new)
replace('''    private fun recognizeMissingLyrics(t:Track,revision:Any?,knownText:String?=null){
        if(stemBusy||lyricsBusy||!lyricSearchCurrent(t,revision)||MixerSession.active)return
        prepareSubtitleModel(t,revision,rawLyrics(t)){track->runRecognizeMissingLyrics(track,lyricRevision(track),knownText)}
    }''','''    private fun recognizeMissingLyrics(t:Track,revision:Any?,knownText:String?=null){
        if(stemBusy||lyricsBusy||!lyricSearchCurrent(t,revision)||MixerSession.active)return
        sheet("Распознать аудио", "Быстрый режим делает один проход и может пропустить слова. Обычный может использовать дополнительный проход и занять больше времени. Результат нужно проверить.",listOf(
            "Быстро · один проход" to {beginRecognizeMissingLyrics(t,revision,knownText,true)},
            "Обычное распознавание" to {beginRecognizeMissingLyrics(t,revision,knownText,false)},
            "Отмена" to {}
        ))
    }
    private fun beginRecognizeMissingLyrics(t:Track,revision:Any?,knownText:String?,fast:Boolean){
        if(stemBusy||lyricsBusy||!lyricSearchCurrent(t,revision)||MixerSession.active)return
        prepareSubtitleModel(t,revision,rawLyrics(t)){track->runRecognizeMissingLyrics(track,lyricRevision(track),knownText,fast)}
    }''')
replace('private fun runRecognizeMissingLyrics(t:Track,revision:Any?,knownText:String?){','private fun runRecognizeMissingLyrics(t:Track,revision:Any?,knownText:String?,fast:Boolean){')
start=s.index('    private fun runRecognizeMissingLyrics(')
end=s.index('    private fun ',start+20)
part=s[start:end]
a='stemWork("Распознаём текст текущего аудиофайла…",{'
b='stemWork(if(fast)"Быстрое распознавание · один проход" else "Распознаём текст текущего аудиофайла…",{'
assert part.count(a)==1;part=part.replace(a,b)
a='''return WhisperLocal.transcribe(this,uri,input,language){updateWork((if(input==null)"Микс · " else "Вокал · ")+it)}'''
b='''return if(fast)WhisperLocal.transcribeFast(this,uri,input,language){updateWork((if(input==null)"Микс · " else "Вокал · ")+it)}
                else WhisperLocal.transcribe(this,uri,input,language){updateWork((if(input==null)"Микс · " else "Вокал · ")+it)}'''
assert part.count(a)==1;part=part.replace(a,b)
a='alternate=if(stem!=null)({candidate(null)})else null,'
b='alternate=if(!fast&&stem!=null)({candidate(null)})else null,'
assert part.count(a)==1;part=part.replace(a,b)
s=s[:start]+part+s[end:]
p.write_text(s)
print('PASS: opt-in single-pass recognition for missing lyrics')
