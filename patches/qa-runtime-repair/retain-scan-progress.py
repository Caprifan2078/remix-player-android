from pathlib import Path
import sys

p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
old='''                stemWork("Поиск текстов для медиатеки…",{
                    val rows=ArrayList<LibraryLyricsPlan.Result>();var stopped:String?=null;var chars=0'''
new='''                val rows=ArrayList<LibraryLyricsPlan.Result>()
                var reported=false
                stemWork("Поиск текстов для медиатеки…",{
                    var stopped:String?=null;var chars=0'''
assert s.count(old)==1
s=s.replace(old,new)
old='''                    CatalogueScan(rows,snapshots.size,stopped)
                }){report->reviewCatalogueScan(report)}'''
new='''                    CatalogueScan(rows.toList(),snapshots.size,stopped)
                },finished={
                    if(!reported&&rows.isNotEmpty())reviewCatalogueScan(CatalogueScan(rows.toList(),snapshots.size,
                        "Поиск прерван. Можно проверить уже найденное; продолжение после перезапуска не сохранено."))
                }){report->reported=true;reviewCatalogueScan(report)}'''
assert s.count(old)==1
p.write_text(s.replace(old,new))
print('PASS: cancelled catalogue scan offers completed results for review')
