"""Preserve translation continuity and bound individual translation requests."""
from pathlib import Path
import shutil
import sys
root=Path(sys.argv[1]); src=root/'app/src/main/java/app/remix/player'; base=Path(__file__).parent
shutil.copyfile(base/'TranslationContinuity.kt',src/'TranslationContinuity.kt')
p=src/'MainActivity.kt'; text=p.read_text()
def replace(old,new):
    global text
    assert text.count(old)==1,(old[:90],text.count(old)); text=text.replace(old,new)
replace('    private fun translationVisibility(t:Track,raw:String):Boolean{','''    /** Keep edited translations for timing-only changes; never overwrite another saved version. */
    private fun carryTranslation(t:Track,before:String,after:String){
        if(before==after)return
        val prefs=getSharedPreferences("translations",MODE_PRIVATE)
        val oldKey=translationKey(t,before);val nextKey=translationKey(t,after)
        if(prefs.contains(nextKey)||!prefs.contains(oldKey))return
        val rows=translated(t,before)
        if(!TranslationContinuity.canCarry(before,after,rows,prefs.contains(nextKey)))return
        prefs.edit().putString(nextKey,JSONArray(rows).toString()).apply()
        val ui=getSharedPreferences("lyrics_ui",MODE_PRIVATE)
        val oldHide="hide_"+oldKey;val newHide="hide_"+nextKey
        if(ui.contains(oldHide)&&!ui.contains(newHide))runCatching{ui.getBoolean(oldHide,false)}.getOrNull()?.let{ui.edit().putBoolean(newHide,it).apply()}
    }
    private fun translationVisibility(t:Track,raw:String):Boolean{''')
replace('if(delta!=0L){target.lyrics=LyricDocument.shift(raw,delta);save()}', '''if(delta!=0L){val old=target.lyrics;target.lyrics=LyricDocument.shift(raw,delta);val saved=try{saveLibrary(true)}catch(e:Exception){false};if(!saved){target.lyrics=old;reindex();error("Не удалось сохранить сдвиг")};carryTranslation(target,raw,rawLyrics(target))}''')
replace('''        if(!saved){live.lyrics=old;reindex();toast("Не удалось сохранить синхронизацию");return false}
        render();''','''        if(!saved){live.lyrics=old;reindex();toast("Не удалось сохранить синхронизацию");return false}
        carryTranslation(live,before,rawLyrics(live))
        render();''')
replace('val raw=t.lyrics.ifBlank{if(t.tempoRatio!=null)TimeStretch.lyrics(entries[groups[i]].lyrics,t.tempoRatio)else ""}', 'val raw=TranslationContinuity.restoreRaw(t.uri,t.group,t.tempoRatio,t.lyrics,entries[groups[i]].lyrics)')
p.write_text(text)
