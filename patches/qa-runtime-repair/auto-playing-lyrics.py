from pathlib import Path
import sys

p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def change(old,new):
    global s
    assert s.count(old)==1, (old[:100],s.count(old))
    s=s.replace(old,new)

change('''    private fun toggleAutoLyrics(){''','''    private fun autoPlayingLyricsEnabled()=getSharedPreferences("play_options",MODE_PRIVATE).getBoolean("auto_lyrics_playing",false)&&autoLyricsEnabled()
    private fun toggleAutoPlayingLyrics(){
        val prefs=getSharedPreferences("play_options",MODE_PRIVATE)
        if(autoPlayingLyricsEnabled()){prefs.edit().putBoolean("auto_lyrics_playing",false).apply();render();return}
        android.app.AlertDialog.Builder(this,R.style.RemixAlert).setTitle("Автопоиск текста при прослушивании")
            .setMessage("Пока приложение открыто и играет песня, оно может искать её текст в LRCLIB. Сервис получит название, исполнителя и длительность; аудио не отправляется. Надёжные совпадения сохраняются, неоднозначные требуют проверки. Распознавание и автоматическая обработка всей библиотеки не запускаются.")
            .setNegativeButton("Отмена",null).setPositiveButton("Включить"){_,_->prefs.edit().putBoolean("auto_lyrics",true).putBoolean("auto_lyrics_playing",true).apply();autoLyricAttempted.clear();render()}.show()
    }
    private fun toggleAutoLyrics(){''')
change('''                val explicit=autoSubtitleGate.finish(ticket)&&uiStarted&&screen=="Текст"
                var afterRender''','''                val explicit=autoSubtitleGate.finish(ticket)&&uiStarted&&screen=="Текст"
                // A completed lookup for an old track must not suppress retries when it is played again.
                if((target==null||!lyricSearchCurrent(target,revision)||subtitleRequestKey(target)!=ticket.key)&&autoLyricAttempted[attemptKey]==Long.MAX_VALUE)autoLyricAttempted.remove(attemptKey)
                var afterRender''')
change('''            val playing=active||p?.isPlaying==true
            val title=''','''            val playing=active||p?.isPlaying==true
            if(!active&&p?.isPlaying==true&&autoPlayingLyricsEnabled())current()?.let{maybeAutoLyrics(it)}
            val title=''')
change('''            "Найти тексты для медиатеки" to {scanLibraryLyrics()},''','''            "Найти тексты для медиатеки" to {scanLibraryLyrics()},
            ("Автопоиск текста при прослушивании: "+if(autoPlayingLyricsEnabled())"вкл." else "выкл.") to {toggleAutoPlayingLyrics()},''')
p.write_text(s)
print('PASS: opt-in foreground playback lookup and stale-track retry')
