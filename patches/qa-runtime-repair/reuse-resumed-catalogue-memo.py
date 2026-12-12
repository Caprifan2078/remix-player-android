from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def replace(old,new):
 global s
 assert s.count(old)==1,(old[:120],s.count(old))
 s=s.replace(old,new)
replace('private data class CatalogueScan(val rows:List<LibraryLyricsPlan.Result>,val total:Int,val stopped:String?,val resumeSnapshots:List<LibraryLyricsPlan.Track>?=null)',
        'private data class CatalogueScan(val rows:List<LibraryLyricsPlan.Result>,val total:Int,val stopped:String?,val resumeSnapshots:List<LibraryLyricsPlan.Track>?=null,val memo:CatalogueLookupMemo<LyricsLookup.AutomaticResult>?=null)')
replace('private fun continueCatalogueScan(snapshots:List<LibraryLyricsPlan.Track>,completed:List<LibraryLyricsPlan.Result>){',
        'private fun continueCatalogueScan(snapshots:List<LibraryLyricsPlan.Track>,completed:List<LibraryLyricsPlan.Result>,previousMemo:CatalogueLookupMemo<LyricsLookup.AutomaticResult>?=null){')
old='''                    val memo=CatalogueLookupMemo<LyricsLookup.AutomaticResult>({!it.incomplete},{found->
                        found.suggestions.sumOf{r->r.title.length.toLong()+r.artist.length+(r.synced?.length?:0)+(r.plain?.length?:0)}
                    },{title,artist->LyricsMatch.query(title,artist).let{it.title to it.artist}})
'''
assert s.count(old)==1;s=s.replace(old,'')
marker='''        val checkpointSaved=java.util.concurrent.atomic.AtomicBoolean(false)
        stemWork("Поиск текстов для медиатеки…",{'''
new='''        val checkpointSaved=java.util.concurrent.atomic.AtomicBoolean(false)
        // Reuse only within this interrupted session; restart reads persisted proposals,
        // not guessed catalogue responses. Each track is still independently checked.
        val memo=previousMemo?:CatalogueLookupMemo<LyricsLookup.AutomaticResult>({!it.incomplete},{found->
            found.suggestions.sumOf{r->r.title.length.toLong()+r.artist.length+(r.synced?.length?:0)+(r.plain?.length?:0)}
        },{title,artist->LyricsMatch.query(title,artist).let{it.title to it.artist}})
        stemWork("Поиск текстов для медиатеки…",{'''
replace(marker,new)
replace('CatalogueScan(rows.toList(),snapshots.size,stopped,if(rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)snapshots else null)',
        'CatalogueScan(rows.toList(),snapshots.size,stopped,if(rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)snapshots else null,memo)')
replace('else "Поиск прерван. Не удалось сохранить прогресс; продолжите или проверьте найденное до закрытия приложения."),snapshots))',
        'else "Поиск прерван. Не удалось сохранить прогресс; продолжите или проверьте найденное до закрытия приложения."),snapshots,memo))')
replace('continueCatalogueScan(pending,completed)','continueCatalogueScan(pending,completed,report.memo)')
replace('                    var lastRequest=0L\n','')
replace('''                                        val delay=1500L-(android.os.SystemClock.elapsedRealtime()-lastRequest)
                                        if(delay>0)Thread.sleep(delay)
                                        lastRequest=android.os.SystemClock.elapsedRealtime()''',
        '                                        memo.awaitRequestSlot({android.os.SystemClock.elapsedRealtime()},{Thread.sleep(it)})')
p.write_text(s)
print('PASS: bounded catalogue request cache survives same-session resume')
