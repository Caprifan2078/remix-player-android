from pathlib import Path
import sys

path=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
text=path.read_text()
old='''}else if(!stemBusy&&!lyricsBusy)body.addView(btn("Синхронизировать автоматически"){autoSyncKnownLyrics(t)}.apply{background=rounded(accent,12);setTextColor(bg)});if(raw.isNotBlank())body.addView(label("Текст без таймкодов",15,muted));if(raw.isNotBlank()){'''
new='''}else if(!stemBusy&&!lyricsBusy){
            body.addView(btn("Найти готовые тайминги онлайн"){findLyricsForTrack(t)})
            body.addView(btn("Быстрая синхронизация · один проход"){autoSyncKnownLyrics(t,true)}.apply{background=rounded(accent,12);setTextColor(bg)})
            body.addView(btn("Обычная синхронизация · может быть дольше"){autoSyncKnownLyrics(t)})
            body.addView(label("Быстрый режим делает один проход; проверьте совпадение строк и слов.",13,muted))
        };if(raw.isNotBlank())body.addView(label("Текст без таймкодов",15,muted));if(raw.isNotBlank()){'''
assert text.count(old)==1
text=text.replace(old,new)
old='''            "Попробуйте уточнить название или вставить готовый текст. Распознавание аудио — отдельное действие.",
            listOf("Найти песню по фрагменту" to {fragmentSearch()},"Изменить запрос" to {manualLyricsSearch(t)},'''
new='''            "В каталоге LRCLIB подходящий текст не найден или поиск не завершён. Попробуйте веб-поиск или уточните запрос.",
            listOf("Искать в интернете · в приложении" to {
                val q=LyricsMatch.discoveryQuery(LyricsMatch.query(title,artist))
                fragmentSearch(listOf(q.artist,q.title).filter{it.isNotBlank()}.joinToString(" ").take(200))
            },"Найти песню по фрагменту" to {fragmentSearch()},"Изменить запрос" to {manualLyricsSearch(t)},'''
assert text.count(old)==1
text=text.replace(old,new)
old='''listOf("Повторить поиск" to {startLyricSearch(t,title,artist)},"Поиск в интернете" to {webSongSearch(title,artist,true)}'''
new='''listOf("Повторить поиск" to {startLyricSearch(t,title,artist)},"Поиск в приложении" to {fragmentSearch(listOf(artist,title).filter{it.isNotBlank()}.joinToString(" ").take(200))},"Поиск в интернете" to {webSongSearch(title,artist,true)}'''
assert text.count(old)==1
path.write_text(text.replace(old,new))
print('PASS: expose one-pass sync and web search from empty catalogue results')
