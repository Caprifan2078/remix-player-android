#!/usr/bin/env python3
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';base=Path(__file__).parent
shutil.copyfile(base/'SubtitleFileImport.kt',src/'SubtitleFileImport.kt')
p=src/'MainActivity.kt'
def edit(a,b,count=1):
    s=p.read_text();assert s.count(a)==count,(a[:120],s.count(a));p.write_text(s.replace(a,b))
edit('''            lyricsBusy=true
            io.execute{
                val result=runCatching{
                    val bytes=contentResolver.openInputStream(uri)?.use{input->''','''            val targetDuration=lyricSearchTargetMs().takeIf{it>0}
            lyricsBusy=true
            io.execute{
                val result=runCatching{
                    val name=runCatching{contentResolver.query(uri,arrayOf(android.provider.OpenableColumns.DISPLAY_NAME),null,null,null)?.use{if(it.moveToFirst())it.getString(0)else null}}.getOrNull()
                    val mime=runCatching{contentResolver.getType(uri)}.getOrNull()
                    val bytes=contentResolver.openInputStream(uri)?.use{input->''')
edit('LyricSync.decodeTextFile(bytes)?:error("Нужен корректный текстовый файл LRC или TXT")','SubtitleFileImport.decode(bytes,name,mime,targetDuration)')
edit('''                        result.onSuccess{raw->
                            val cues=Lrc.parse(raw)''','''                        result.onSuccess{imported->
                            val raw=imported.raw
                            val cues=Lrc.parse(raw)''')
edit('''                            sheet(if(cues.isEmpty())"Импорт TXT" else "Импорт LRC",plain.take(900)+"\\n\\n"+(if(request.before.isNotBlank())"Заменить текущий текст только после подтверждения." else "Сохранить для текущей песни?"),actions)''','''                            val title=when(imported.format){SubtitleFileImport.Format.SRT->"Импорт SRT";SubtitleFileImport.Format.VTT->"Импорт VTT";else->if(cues.isEmpty())"Импорт TXT" else "Импорт LRC"}
                            val details=if(imported.format==SubtitleFileImport.Format.TEXT)"" else "\\n\\nСтрок: "+imported.cues+" · явных меток слов: "+imported.wordMarkers+". Сохраняются начала строк и существующие пословные метки. Концы строк и оформление не переносятся. Проверьте, что субтитры относятся к этой версии песни."+(if(targetDuration==null)" Длительность песни пока неизвестна." else "")
                            sheet(title,plain.take(900)+details+"\\n\\n"+(if(request.before.isNotBlank())"Заменить текущий текст только после подтверждения." else "Сохранить для текущей песни?"),actions)''')
edit('lyricFilePicker.launch(arrayOf("text/*","application/octet-stream","application/x-lrc"))','lyricFilePicker.launch(arrayOf("text/*","application/octet-stream","application/x-lrc","application/x-subrip","application/vtt"))')
# Route the former duplicate importer through the existing guarded preview path as well.
edit('btn("Импортировать LRC / TXT"){lyricTarget=t.uri;lyricRevision=lyricRevision(t);lyricPicker.launch(arrayOf("*/*"))}','btn("Импортировать LRC / TXT"){importLyricFile(t)}')
edit('Импортировать LRC / TXT','Импортировать LRC / TXT / SRT / VTT',3)
print('PASS: shared subtitle file picker, explicit format preview, existing revision/confirmation guards')
