from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]); src=root/'app/src/main/java/app/remix/player'; p=src/'MainActivity.kt'
shutil.copyfile(Path(__file__).with_name('CatalogueScanCheckpoint.kt'),src/'CatalogueScanCheckpoint.kt')
tests=root/'app/src/androidTest/java/app/remix/player';tests.mkdir(parents=True,exist_ok=True)
shutil.copyfile(Path(__file__).with_name('CatalogueScanCheckpointTest.kt'),tests/'CatalogueScanCheckpointTest.kt')
s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a))
 s=s.replace(a,b)
edit('Проверка может занять время. Продолжение доступно только до закрытия приложения; после перезапуска поиск нужно начать заново.', 'Проверка может занять время. Результаты периодически сохраняются для продолжения; новый поиск заменит предыдущее сохранение.')
edit('''    private fun scanLibraryLyrics(){''','''    private fun catalogueCheckpoint()=java.io.File(filesDir,"catalogue-lyrics-checkpoint.json")
    private fun restoreCatalogueScan(){
        if(stemBusy||lyricsBusy||scanBusy||MixerSession.active){toast("Дождитесь завершения текущей операции");return}
        stemWork("Восстановление поиска текстов…",{CatalogueScanCheckpoint.load(catalogueCheckpoint())}){saved->
            if(saved==null)toast("Не удалось прочитать сохранённый поиск")
            else reviewCatalogueScan(CatalogueScan(saved.rows,saved.tracks.size,
                "Восстановлено после перезапуска. Изменённые треки не будут перезаписаны.",saved.tracks))
        }
    }
    private fun scanLibraryLyrics(){''')
edit('''        var reported=false
        stemWork("Поиск текстов для медиатеки…",{''','''        var reported=false
        val checkpointSaved=java.util.concurrent.atomic.AtomicBoolean(false)
        stemWork("Поиск текстов для медиатеки…",{''')
edit('''                    var stopped:String?=null;var chars=rows.sumOf{it.raw?.length?:0}''','''                    var stopped:String?=null;var chars=rows.sumOf{it.raw?.length?:0}
                    var checkpointOk=CatalogueScanCheckpoint.save(catalogueCheckpoint(),snapshots,rows)''')
edit('''                        chars+=next;rows.add(r)
                        if(r.status==LibraryLyricsPlan.Status.NETWORK)''','''                        chars+=next;rows.add(r)
                        if(rows.size%5==0||r.status==LibraryLyricsPlan.Status.NETWORK||rows.size==snapshots.size)
                            checkpointOk=CatalogueScanCheckpoint.save(catalogueCheckpoint(),snapshots,rows)
                        if(r.status==LibraryLyricsPlan.Status.NETWORK)''')
# Flush the final partial group even if lookup is interrupted by cancellation.
# AtomicFile leaves the last successful checkpoint in place on write failure.
edit('for((i,t) in snapshots.withIndex().drop(rows.size)){', 'try {\n                    for((i,t) in snapshots.withIndex().drop(rows.size)){')
edit('''                    CatalogueScan(rows.toList(),snapshots.size,stopped,if(rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)snapshots else null)''', '''                    } finally {
                        if(rows.isNotEmpty()&&(rows.size%5!=0||!checkpointOk))
                            checkpointOk=CatalogueScanCheckpoint.save(catalogueCheckpoint(),snapshots,rows)
                        checkpointSaved.set(checkpointOk)
                    }
                    CatalogueScan(rows.toList(),snapshots.size,stopped,if(rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)snapshots else null)''')
edit('''                    CatalogueScan(rows.toList(),snapshots.size,stopped,if(rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)snapshots else null)''','''                    if(!checkpointOk)stopped=listOfNotNull(stopped,"Не удалось сохранить прогресс; продолжение после закрытия приложения недоступно.").joinToString("\\n")
                    CatalogueScan(rows.toList(),snapshots.size,stopped,if(rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)snapshots else null)''')
edit('''"Поиск прерван. Можно продолжить в этой сессии или проверить найденное.",snapshots))''','''(if(checkpointSaved.get()) "Поиск прерван. Результаты сохранены; можно продолжить или проверить найденное."
                         else "Поиск прерван. Не удалось сохранить прогресс; продолжите или проверьте найденное до закрытия приложения."),snapshots))''')
edit('''            "Найти тексты для медиатеки" to {scanLibraryLyrics()},''','''            "Найти тексты для медиатеки" to {scanLibraryLyrics()},
            "Восстановить поиск текстов" to {restoreCatalogueScan()},''')
p.write_text(s)
print('PASS: catalogue checkpoint wired to bounded private storage')
