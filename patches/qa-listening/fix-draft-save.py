"""Apply after the foreground draft editor has been installed."""
from pathlib import Path
import sys

p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def replace(old,new):
    global s
    assert s.count(old)==1, (old[:120],s.count(old))
    s=s.replace(old,new)
replace('''    private fun saveLyricTiming(t:Track,revision:Any?,before:String,raw:String){
        val live=libraryIndex.get(t.uri)
        if(raw.isBlank()||live==null||!lyricSearchCurrent(t,revision)||rawLyrics(live)!=before){
            toast("Композиция или текст изменились");return
        }
        val retained=LyricVersionCache.preserveTiming(before,raw)
        if(retained==null){toast("Синхронный текст сохранён. Другие слова замените в редакторе LRC.");return}
        val old=live.lyrics;live.lyrics=retained
        if(!saveLibrary(true)){live.lyrics=old;reindex();toast("Не удалось сохранить синхронизацию");return}
        render();toast(if(Lrc.parse(retained).isEmpty())"Текст сохранён" else "Синхронизация сохранена")
    }''','''    private fun saveLyricTiming(t:Track,revision:Any?,before:String,raw:String):Boolean{
        val live=libraryIndex.get(t.uri)
        if(raw.isBlank()||live==null||!lyricSearchCurrent(t,revision)||rawLyrics(live)!=before){
            toast("Композиция или текст изменились");return false
        }
        val retained=LyricVersionCache.preserveTiming(before,raw)
        if(retained==null){toast("Синхронный текст сохранён. Другие слова замените в редакторе LRC.");return false}
        val old=live.lyrics;live.lyrics=retained
        val saved=try{saveLibrary(true)}catch(e:Exception){false}
        if(!saved){live.lyrics=old;reindex();toast("Не удалось сохранить синхронизацию");return false}
        render();toast(if(Lrc.parse(retained).isEmpty())"Текст сохранён" else "Синхронизация сохранена")
        return true
    }''')
replace('''            .setPositiveButton("Сохранить субтитры") { _, _ -> saveLyricTiming(t, revision, before, draft.lrc()) }''', '''            .setPositiveButton("Сохранить субтитры", null)''')
replace('''        dialog.show()
        val list = dialog.listView''','''        dialog.show()
        val save = dialog.getButton(android.app.AlertDialog.BUTTON_POSITIVE)
        save.setOnClickListener {
            if (saveLyricTiming(t, revision, before, draft.lrc())) dialog.dismiss()
            else save.text = "Повторить"
        }
        val list = dialog.listView''')
p.write_text(s)
