from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def replace_in_function(name,end_marker,old,new):
 global s
 start=s.index('    private fun '+name+'(');end=s.index(end_marker,start)
 section=s[start:end];assert section.count(old)==1,(name,old[:100],section.count(old))
 section=section.replace(old,new);s=s[:start]+section+s[end:]
replace_in_function('recognizeLyrics','    private data class TaggedMp3Request',
 'val original=if(t.tempoRatio!=null)tracks.find{it.uri==t.group}?:t else t;',
 'val original=t;')
replace_in_function('recognizeWhisper','    private fun neuralStudio(',
 'val original=if(t.tempoRatio!=null)libraryIndex.get(t.group)?:t else t;',
 'val original=t;')
# Route the legacy one-tap catalogue action through the existing review flow.
start=s.index('body.addView(btn(if(lyricsBusy)"Поиск текста…" else "Найти синхронный текст (онлайн)")')
end=s.index('});maybeAutoLyrics(t)',start)
old=s[start:end]
assert 'target.lyrics=if(ratioBefore!=null)TimeStretch.lyrics(raw,ratioBefore)else raw' in old
new='''body.addView(btn(if(lyricsBusy)"Поиск текста…" else "Найти синхронный текст (онлайн)"){
        if(!lyricsBusy)android.app.AlertDialog.Builder(this,R.style.RemixAlert).setTitle("Поиск в LRCLIB")
            .setMessage("Сервису будут переданы название песни, исполнитель и длительность; аудио не отправляется. Результаты можно проверить перед сохранением.")
            .setNegativeButton("Отмена",null).setPositiveButton("Найти"){_,_->findLyricsForTrack(t)}.show()
    '''
s=s[:start]+new+s[end:]
p.write_text(s)
print('PASS: recognition uses selected audio; legacy catalogue action opens review')
