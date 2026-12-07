"""Install lyric-fragment search and the translation review/export actions."""
from pathlib import Path
import shutil
import sys

base = Path(__file__).parent
root = Path(sys.argv[1])
src = root / 'app/src/main/java/app/remix/player'
activity = src / 'MainActivity.kt'

def edit(path, old, new):
    code = path.read_text()
    assert code.count(old) == 1, (path, old[:90])
    path.write_text(code.replace(old, new))

shutil.copyfile(base / 'FragmentSearch.kt', src / 'FragmentSearch.kt')
edit(root / 'app/build.gradle.kts', 'dependencies {', 'dependencies {\n    implementation("org.jsoup:jsoup:1.24.1")')
edit(activity, '    private fun manualLyricsSearch(', (base / 'fragment-ui.kt.inc').read_text() + '    private fun manualLyricsSearch(')
edit(activity, 'body.addView(lyricHeader);val t=libraryIndex.get(MixerSession.request?.source)?:current();if(t==null){body.addView(label("Сначала включите композицию.",14,muted));return}', 'body.addView(lyricHeader);val t=libraryIndex.get(MixerSession.request?.source)?:current();if(t==null){body.addView(btn("Найти песню по фрагменту"){fragmentSearch()});body.addView(label("Сначала включите композицию.",14,muted));return}')
edit(activity, 'actions.add(0,"Найти по названию', 'actions.add(0,"Найти песню по фрагменту" to {fragmentSearch()});actions.add(0,"Найти по названию')
edit(activity, 'val inputActions=row()', 'body.addView(btn("Найти песню по фрагменту"){fragmentSearch()});val inputActions=row()')
edit(activity, '        showLyricPanel(dialog,panel)\n    }\n    /** Always keep', '        panel.addView(btn("Найти песню по фрагменту"){dialog.dismiss();fragmentSearch()})\n        showLyricPanel(dialog,panel)\n    }\n    /** Always keep')
edit(activity, 'listOf("Изменить запрос" to {manualLyricsSearch(t)},', 'listOf("Найти песню по фрагменту" to {fragmentSearch()},"Изменить запрос" to {manualLyricsSearch(t)},')
edit(activity, '                body.addView(header)\n                body.addView(label(translatedRows', '''                body.addView(header)
                body.addView(btn("Исправить перевод"){editSavedTranslation(t,raw,translatedRows)})
                val show=translationVisibility(t,raw)
                if(show)body.addView(label(translatedRows''')
edit(activity, 'if(visibleTranslation.isNotEmpty())body.addView(btn("Убрать перевод")', '''if(visibleTranslation.isNotEmpty()){
            val rows=visibleTranslation
            body.addView(btn("Исправить перевод"){editSavedTranslation(t,raw,rows)})
            if(!translationVisibility(t,raw))visibleTranslation=emptyList()
        };if(translated(t,raw).isNotEmpty())body.addView(btn("Убрать перевод")''')
edit(activity, '    private fun chooseTranslation(', '''    private fun translationVisibility(t:Track,raw:String):Boolean{
        val prefs=getSharedPreferences("lyrics_ui",MODE_PRIVATE)
        val key="hide_"+translationKey(t,raw)
        val show=!prefs.getBoolean(key,false)
        body.addView(btn(if(show)"Скрыть перевод" else "Показать перевод"){
            prefs.edit().putBoolean(key,show).apply();render()
        })
        return show
    }
    private fun chooseTranslation(''')
edit(activity, '.setTitle("Экспорт синхронного текста").setItems(arrayOf("LRC · строки и слова","SRT · строки, длительность оценивается"))', '.setTitle("Экспорт синхронного текста").setItems((listOf("LRC · строки и слова","SRT · строки, длительность оценивается")+if(PortableSettings.validateTranslation(raw,translated(t,raw)))listOf("SRT · оригинал и перевод")else emptyList()).toTypedArray())')
edit(activity, 'subtitleSnapshot=if(i==0)raw else SubtitleExport.srt(raw);', 'subtitleSnapshot=when(i){0->raw;1->SubtitleExport.srt(raw);else->{val rows=translated(t,raw);require(PortableSettings.validateTranslation(raw,rows));SubtitleExport.srt(raw,rows)}};')

export=src/'SubtitleExport.kt'
edit(export,'fun srt(raw:String):String{','fun srt(raw:String,translation:List<String>?=null):String{')
edit(export,'val lines=Lrc.parse(raw).filter{it.ms in 0..(24*3600000L)}.groupBy{it.ms}', '''val cues=Lrc.parse(raw)
        require(translation==null || translation.size==cues.size)
        val lines=cues.withIndex().filter{it.value.ms in 0..(24*3600000L)}.groupBy{it.value.ms}''')
edit(export,'val parsed=items.map(WordLyrics::parse)','val parsed=items.map{WordLyrics.parse(it.value)}')
edit(export,'val text=parsed.map{it.text.trim()}.filter{it.isNotBlank()}.distinct().joinToString("\\n")','''val text=parsed.flatMapIndexed{index,line->
                val original=line.text.trim()
                val translated=translation?.get(items[index].index)?.trim().orEmpty()
                if(original.isBlank())emptyList() else listOf(original,translated).filter{it.isNotBlank()}
            }.distinct().joinToString("\\n")''')

shutil.copyfile(base / 'SubtitleDraft.kt', src / 'SubtitleDraft.kt')
edit(activity, r'''                val preview=Lrc.parse(raw).take(8).joinToString("\n"){WordLyrics.parse(it).text}
                sheet("Черновик субтитров",preview+"\n\nТайминги получены из аудио. Проверьте слова при прослушивании.",listOf("Сохранить субтитры" to {saveLyricTiming(t,revision,before,raw)}))''',
     '                reviewSubtitleDraft(t,revision,before,raw)')
edit(activity, '    private fun runRecognizeMissingLyrics(',
     (base / 'draft-ui.kt.inc').read_text() + '    private fun runRecognizeMissingLyrics(')

import subprocess
subprocess.run([sys.executable, str(base.parent/'qa-listening/apply.py'), str(root)], check=True)
