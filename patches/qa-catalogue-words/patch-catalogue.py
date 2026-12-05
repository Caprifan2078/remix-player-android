#!/usr/bin/env python3
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';base=Path(__file__).parent
shutil.copyfile(base/'CatalogueWordLyrics.kt',src/'CatalogueWordLyrics.kt')
p=src/'LyricsLookup.kt'
s=p.read_text()
a='    private fun row(j:JSONObject):Result?{'
b='    internal fun row(j:JSONObject):Result?{'
assert s.count(a)==1
s=s.replace(a,b)
a='        val synced=value("syncedLyrics")?.takeIf{Lrc.parse(it).isNotEmpty()}\n        val plain=value("plainLyrics")'
b='''        val legacy=value("syncedLyrics")?.takeIf{Lrc.parse(it).isNotEmpty()}
        val synced=if(j.optBoolean("hasWordSync",false)&&legacy!=null)
            CatalogueWordLyrics.enhance(legacy,value("lyricsfile"),title,artist,seconds) else legacy
        val plain=value("plainLyrics")'''
assert s.count(a)==1
p.write_text(s.replace(a,b))
print('PASS: word timing enrichment on catalogue row, old JSON and legacy LRC fallback retained')
