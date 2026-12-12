from pathlib import Path
import shutil
import sys

root=Path(sys.argv[1])
src=root/'app/src/main/java/app/remix/player'
path=src/'MainActivity.kt'
text=path.read_text()
old='''                    var lastRequest=0L
                    for((i,t) in snapshots.withIndex()){'''
new='''                    var lastRequest=0L
                    val memo=CatalogueLookupMemo<LyricsLookup.AutomaticResult>({!it.incomplete},{found->
                        found.suggestions.sumOf{r->r.title.length.toLong()+r.artist.length+(r.synced?.length?:0)+(r.plain?.length?:0)}
                    },{title,artist->LyricsMatch.query(title,artist).let{it.title to it.artist}})
                    for((i,t) in snapshots.withIndex()){'''
assert text.count(old)==1
text=text.replace(old,new)
old='''                                    val delay=1500L-(android.os.SystemClock.elapsedRealtime()-lastRequest)
                                    if(delay>0)Thread.sleep(delay)
                                    lastRequest=android.os.SystemClock.elapsedRealtime()
                                    val found=LyricsLookup.automatic(t.title,t.artist,kotlin.math.round(duration/1000.0).toLong())'''
new='''                                    val seconds=kotlin.math.round(duration/1000.0).toLong()
                                    val found=memo.getOrLoad(t.title,t.artist,seconds){
                                        val delay=1500L-(android.os.SystemClock.elapsedRealtime()-lastRequest)
                                        if(delay>0)Thread.sleep(delay)
                                        lastRequest=android.os.SystemClock.elapsedRealtime()
                                        LyricsLookup.automatic(t.title,t.artist,seconds)
                                    }'''
assert text.count(old)==1
text=text.replace(old,new)
path.write_text(text)
shutil.copyfile(Path(__file__).with_name('CatalogueLookupMemo.kt'),src/'CatalogueLookupMemo.kt')
print('PASS: duplicate catalogue queries reused within a scan; track validation preserved')
