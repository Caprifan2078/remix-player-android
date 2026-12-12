#!/usr/bin/env python3
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';base=Path(__file__).parent
shutil.copyfile(base/'LibraryLyricsPlan.kt',src/'LibraryLyricsPlan.kt')
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:100],s.count(a));p.write_text(s.replace(a,b))
p=src/'LyricsMatch.kt'
edit(p,'return (primary.take(1)+punctuationPath+primary.drop(1).take(3)+titleOnly+layout+primary.drop(4)+alternate).distinct().take(6)','return (primary.take(1)+punctuationPath+primary.drop(1).take(3)+titleOnly+listOfNotNull(bilingualOriginal)+layout+primary.drop(4)+alternate).distinct().take(6)')
p=src/'MainActivity.kt'
edit(p,'    private fun libraryMenu(){','''    private fun catalogueSnapshot(t:Track)=LibraryLyricsPlan.Track(t.uri,t.title,t.artist,t.group,t.tempoRatio,t.lyrics,rawLyrics(t))
    private data class CatalogueScan(val rows:List<LibraryLyricsPlan.Result>,val total:Int,val stopped:String?)
    private fun scanLibraryLyrics(){
        if(stemBusy||lyricsBusy||scanBusy||MixerSession.active){toast("Дождитесь завершения текущей операции");return}
        val selected=selectedPlaylist?.let{playlists[it]}
        val scope=tracks.filter{selected==null||it.group in selected}
        if(scope.isEmpty()){toast("Нет песен для проверки");return}
        if(scope.size>1000){toast("Для проверки более 1000 файлов выберите отдельный плейлист");return}
        val snapshots=scope.sortedBy{if(it.uri==it.group)0 else 1}.map(::catalogueSnapshot)
        android.app.AlertDialog.Builder(this,R.style.RemixAlert).setTitle("Найти тексты для медиатеки")
            .setMessage("Файлов: "+snapshots.size+". LRCLIB получает только название, исполнителя и длительность. Уже синхронизированные песни не изменяются. Сначала покажем предложения; ИИ не запустится. Проверка может занять время.")
            .setNegativeButton("Отмена",null).setPositiveButton("Проверить"){_,_->
                if(stemBusy||lyricsBusy||MixerSession.active)return@setPositiveButton
                stemWork("Поиск текстов для медиатеки…",{
                    val rows=ArrayList<LibraryLyricsPlan.Result>();var stopped:String?=null;var chars=0
                    var lastRequest=0L
                    for((i,t) in snapshots.withIndex()){
                        if(Thread.currentThread().isInterrupted)throw InterruptedException()
                        updateWork("Тексты: "+(i+1)+" / "+snapshots.size)
                        val r=when{
                            !LibraryLyricsPlan.eligible(t)->LibraryLyricsPlan.Result(t,LibraryLyricsPlan.Status.UNCHANGED)
                            !LibraryLyricsPlan.hasIdentity(t)->LibraryLyricsPlan.Result(t,LibraryLyricsPlan.Status.REVIEW)
                            else->{
                                val duration=try{val retriever=MediaMetadataRetriever();try{retriever.setDataSource(this,Uri.parse(t.id));retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()?:0L}finally{runCatching{retriever.release()}}}catch(e:Exception){if(Thread.currentThread().isInterrupted)throw InterruptedException();0L}
                                if(duration !in 5000L..Lrc.MAX_MS)LibraryLyricsPlan.Result(t,LibraryLyricsPlan.Status.UNREADABLE)
                                else try{
                                    val delay=1500L-(android.os.SystemClock.elapsedRealtime()-lastRequest)
                                    if(delay>0)Thread.sleep(delay)
                                    lastRequest=android.os.SystemClock.elapsedRealtime()
                                    val found=LyricsLookup.automatic(t.title,t.artist,kotlin.math.round(duration/1000.0).toLong())
                                    LibraryLyricsPlan.propose(t,duration,found.suggestions.map{LibraryLyricsPlan.Candidate(it.title,it.artist,it.seconds,it.synced,it.plain)},found.incomplete)
                                }catch(e:Exception){if(e is InterruptedException||Thread.currentThread().isInterrupted)throw InterruptedException();LibraryLyricsPlan.Result(t,LibraryLyricsPlan.Status.NETWORK)}
                            }
                        }
                        val next=r.raw?.length?:0
                        if(chars+next>8_000_000){stopped="Достигнут предел размера предложений. Примените выбранные результаты и повторите проверку.";break}
                        chars+=next;rows.add(r)
                        if(r.status==LibraryLyricsPlan.Status.NETWORK){stopped="Каталог не ответил полностью. Проверьте сеть и повторите поиск для оставшихся файлов.";break}
                    }
                    CatalogueScan(rows,snapshots.size,stopped)
                }){report->reviewCatalogueScan(report)}
            }.show()
    }
    private fun reviewCatalogueScan(report:CatalogueScan){
        val proposals=report.rows.filter{it.raw!=null}
        fun n(s:LibraryLyricsPlan.Status)=report.rows.count{it.status==s}
        val summary="Проверено: "+report.rows.size+" / "+report.total+"\\nС готовыми таймингами: "+n(LibraryLyricsPlan.Status.TIMED)+" · только слова: "+n(LibraryLyricsPlan.Status.WORDS)+"\\nБез изменений: "+n(LibraryLyricsPlan.Status.UNCHANGED)+" · проверить вручную: "+n(LibraryLyricsPlan.Status.REVIEW)+"\\nНе найдено: "+n(LibraryLyricsPlan.Status.NOT_FOUND)+" · файл недоступен: "+n(LibraryLyricsPlan.Status.UNREADABLE)+(report.stopped?.let{"\\n"+it}?:"")
        val actions=mutableListOf<Pair<String,()->Unit>>()
        if(proposals.isNotEmpty())actions.add("Проверить и применить предложения · "+proposals.size to {
            val checked=BooleanArray(proposals.size){true}
            val labels=proposals.map{r->(if(r.status==LibraryLyricsPlan.Status.TIMED)"Тайминги · " else "Слова · ")+r.track.title+" — "+r.track.artist}.toTypedArray()
            android.app.AlertDialog.Builder(this,R.style.RemixAlert).setTitle("Выберите изменения").setMultiChoiceItems(labels,checked){_,i,value->checked[i]=value}
                .setNegativeButton("Отмена",null).setPositiveButton("Применить выбранное"){_,_->
                    if(stemBusy||lyricsBusy||MixerSession.active){toast("Другая операция выполняется");return@setPositiveButton}
                    val previous=ArrayList<Pair<Track,String>>();var stale=0
                    for((i,r) in proposals.withIndex())if(checked[i]){
                        val live=libraryIndex.get(r.track.id)
                        if(live==null||!LibraryLyricsPlan.canApply(r,catalogueSnapshot(live))){stale++;continue}
                        previous.add(live to live.lyrics);live.lyrics=requireNotNull(r.raw)
                    }
                    if(previous.isNotEmpty()&&!saveLibrary(true)){previous.forEach{(t,old)->t.lyrics=old};reindex();toast("Не удалось сохранить; изменения отменены")}
                    else toast("Сохранено: "+previous.size+" · пропущено изменённых: "+stale)
                    render()
                }.show()
        })
        actions.add("Закрыть" to {})
        sheet("Результаты поиска текстов",summary,actions)
    }
    private fun libraryMenu(){''')
edit(p,'            "Найти музыку на телефоне" to {requestScan()},','            "Найти музыку на телефоне" to {requestScan()},\n            "Найти тексты для медиатеки" to {scanLibraryLyrics()},')
print('PASS: bounded catalogue scan, review before writes, revision guards, bilingual manual fallback')
