from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a))
 s=s.replace(a,b)
# The pending scan currently lives only in memory. Tell users before they start
# a potentially long library scan, rather than implying restart recovery.
edit('Проверка может занять время.', 'Проверка может занять время. Продолжение доступно только до закрытия приложения; после перезапуска поиск нужно начать заново.')
edit('private data class CatalogueScan(val rows:List<LibraryLyricsPlan.Result>,val total:Int,val stopped:String?)','private data class CatalogueScan(val rows:List<LibraryLyricsPlan.Result>,val total:Int,val stopped:String?,val resumeSnapshots:List<LibraryLyricsPlan.Track>?=null)')
edit('''                val rows=ArrayList<LibraryLyricsPlan.Result>()
                var reported=false
                stemWork("Поиск текстов для медиатеки…",{
                    var stopped:String?=null;var chars=0''','''                continueCatalogueScan(snapshots,emptyList())
            }.show()
    }
    private fun continueCatalogueScan(snapshots:List<LibraryLyricsPlan.Track>,completed:List<LibraryLyricsPlan.Result>){
        if(stemBusy||lyricsBusy||scanBusy||MixerSession.active){toast("Дождитесь завершения текущей операции");return}
        if(completed.size>snapshots.size)return
        val rows=ArrayList(completed)
        var reported=false
        stemWork("Поиск текстов для медиатеки…",{
                    var stopped:String?=null;var chars=rows.sumOf{it.raw?.length?:0}''')
edit('for((i,t) in snapshots.withIndex()){','for((i,t) in snapshots.withIndex().drop(rows.size)){')
edit('''                    CatalogueScan(rows.toList(),snapshots.size,stopped)
                },finished={
                    if(!reported&&rows.isNotEmpty())reviewCatalogueScan(CatalogueScan(rows.toList(),snapshots.size,
                        "Поиск прерван. Можно проверить уже найденное; продолжение после перезапуска не сохранено."))
                }){report->reported=true;reviewCatalogueScan(report)}
            }.show()
    }''','''                    CatalogueScan(rows.toList(),snapshots.size,stopped)
                },finished={
                    if(!reported)reviewCatalogueScan(CatalogueScan(rows.toList(),snapshots.size,
                        "Поиск прерван. Можно продолжить в этой сессии или проверить найденное.",snapshots))
                }){report->reported=true;reviewCatalogueScan(report)}
    }''')
edit('''        val actions=mutableListOf<Pair<String,()->Unit>>()
        if(proposals.isNotEmpty())actions.add("Проверить и применить предложения · "+proposals.size''','''        val actions=mutableListOf<Pair<String,()->Unit>>()
        val pending=report.resumeSnapshots
        if(pending!=null&&report.rows.size<pending.size)actions.add("Продолжить поиск · "+report.rows.size+" / "+pending.size to {
            continueCatalogueScan(pending,report.rows)
        })
        if(proposals.isNotEmpty())actions.add("Проверить и применить предложения · "+proposals.size''')
# Preserve successful results on a network failure; retry the failed track only.
edit('CatalogueScan(rows.toList(),snapshots.size,stopped)\n                },finished=', 'CatalogueScan(rows.toList(),snapshots.size,stopped,if(rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)snapshots else null)\n                },finished=')
edit('''        if(pending!=null&&report.rows.size<pending.size)actions.add("Продолжить поиск · "+report.rows.size+" / "+pending.size to {
            continueCatalogueScan(pending,report.rows)
        })''','''        val completed=if(report.rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)report.rows.dropLast(1) else report.rows
        if(pending!=null&&completed.size<pending.size)actions.add("Продолжить поиск · "+completed.size+" / "+pending.size to {
            continueCatalogueScan(pending,completed)
        })''')
p.write_text(s)
print('PASS: interrupted catalogue scan can continue in the same session')
