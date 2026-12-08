"""Allow reselecting a known SAF file to renew read access, and diagnose failed sources."""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]); src=root/'app/src/main/java/app/remix/player';base=Path(__file__).parent
p=src/'MainActivity.kt';s=p.read_text()
for name in ('AudioSourceCheck.kt','LocalAudioInspection.kt'):
    shutil.copyfile(base/name,src/name)
a=s.index('    private val picker=registerForActivityResult(ActivityResultContracts.OpenMultipleDocuments())');b=s.index('    private var exportSource:',a)
old=s[a:b]
assert 'filter{it.toString() !in existing}' in old and 'takePersistableUriPermission' in old
new='''    private val picker=registerForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        val target=addingTo; addingTo=null
        if(uris.isEmpty()) return@registerForActivityResult
        val existing=tracks.map{it.uri}.toSet();val pending=uris.distinct()
        toast("Проверка: ${pending.size} файлов")
        io.execute {
            var renewed=0
            val failures=linkedMapOf<AudioSourceCheck.Access,Int>()
            val result=pending.mapNotNull { uri ->
                val access=AudioSourceCheck.prepare({contentResolver.openInputStream(uri)},{contentResolver.takePersistableUriPermission(uri,Intent.FLAG_GRANT_READ_URI_PERMISSION)})
                if(access!=AudioSourceCheck.Access.READY){failures[access]=(failures[access]?:0)+1;return@mapNotNull null}
                if(uri.toString() in existing){renewed++;return@mapNotNull null}
                val name=runCatching{contentResolver.query(uri,arrayOf(android.provider.OpenableColumns.DISPLAY_NAME),null,null,null)?.use{if(it.moveToFirst())it.getString(0) else null}}.getOrNull()?:"Аудио"
                var title=name.substringBeforeLast('.');var artist="Неизвестный исполнитель";var album=""
                try { val retriever=MediaMetadataRetriever()
                    try{retriever.setDataSource(this,uri);title=retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_TITLE)?:title;artist=retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ARTIST)?:artist;album=retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ALBUM).orEmpty()}
                    finally{runCatching{retriever.release()}}
                }catch(e:InterruptedException){throw e}catch(_:Exception){}
                Track(uri.toString(),title,artist,target?:uri.toString(),album=album,folder=uri.lastPathSegment?.substringBeforeLast('/', "").orEmpty())
            }
            runOnUiThread {
                if(isDestroyed||isFinishing)return@runOnUiThread
                val known=tracks.map{it.uri}.toHashSet();var added=0
                result.forEach{if(known.add(it.uri)){it.group=GroupEdit.importRoot(target,it.uri){id->libraryIndex.get(id)?.group};tracks.add(it);added++}}
                if(added>0)save()
                render()
                val summary="Добавлено: $added · доступ обновлён: $renewed"
                if(failures.isEmpty())toast(summary)
                else android.app.AlertDialog.Builder(this,R.style.RemixAlert).setTitle("Результат выбора файлов")
                    .setMessage(summary+"\\n\\n"+failures.entries.joinToString("\\n"){(reason,count)->"${reason.message}: $count"})
                    .setPositiveButton("Понятно",null).show()
            }
        }
    }
    private fun inspectAudioSource(t:Track){
        if(libraryIndex.get(t.uri)==null){toast("Композиция уже удалена");return}
        val uri=Uri.parse(t.uri)
        val error=controller?.takeIf{it.currentMediaItem?.mediaId==t.uri}?.playerError?.errorCode
        toast("Проверка аудиофайла…")
        io.execute{
            val report=LocalAudioInspection.inspect(this,uri)
            runOnUiThread{
                if(isDestroyed||isFinishing||libraryIndex.get(t.uri)==null)return@runOnUiThread
                val details=report.message()+if(error!=null)"\\n\\nПоследняя ошибка плеера: ${PlaybackRecovery.errorText(error)} ($error)" else ""
                val hint=if(report.access==AudioSourceCheck.Access.DENIED||report.access==AudioSourceCheck.Access.UNAVAILABLE)"\\n\\nВыберите тот же файл через импорт, чтобы обновить доступ. Дубликат не создаётся." else ""
                android.app.AlertDialog.Builder(this,R.style.RemixAlert).setTitle("Диагностика аудиофайла").setMessage(details+hint).setPositiveButton("Понятно",null).show()
            }
        }
    }
'''
s=s[:a]+new+s[b:]
def replace(old,new):
    global s
    assert s.count(old)==1,(old[:90],s.count(old));s=s.replace(old,new)
replace('"Вырезать аудиофрагмент" to {if(current()?.uri==t.uri)clipDialog(t)},','"Вырезать аудиофрагмент" to {if(current()?.uri==t.uri)clipDialog(t)},\n                "Диагностика аудиофайла" to {inspectAudioSource(t)},')
replace('"Редактировать сведения…")){_,i->when(i)','"Редактировать сведения…","Диагностика аудиофайла")){_,i->when(i)')
replace('7->editTrackMetadata(t)}}.show()}','7->editTrackMetadata(t);8->inspectAudioSource(t)}}.show()}')
replace('"Сравнить техническое качество" to {compareQuality(t)},','"Сравнить техническое качество" to {compareQuality(t)},\n                "Диагностика аудиофайла" to {inspectAudioSource(t)},')
p.write_text(s)
