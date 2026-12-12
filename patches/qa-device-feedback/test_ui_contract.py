import sys
from pathlib import Path
s=(Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt').read_text()
checks={
 'cancel after recreation': 'workGate.current()?.let{ticket->' in s,
 'progress owner check': 'workGate.acceptsProgress(ticket)' in s,
 'cancel state authoritative': 'workGate.current()?.cancelled==true' in s,
 'manual search independent queue': 'manualLyricSearchIo.replace {' in s,
 'cancelled search cannot publish': 'manualLyricGeneration!=request' in s,
 'manual search explicit preview': 'if(rows.isEmpty())lyricFallback(t,rev,title,artist,found.incomplete)\n                            else showLyricSearchResults' in s,
 'browser copy fallback': 'Копировать ссылку' in s,
 'translation draft not autosaved': 'reviewTranslation(t,raw,lines,previous)' in s,
 'translation review compares saved previous': 'translated(t,raw)!=previous' in s,
 'translation review can inspect original without discarding draft': '.setNeutralButton("Оригинал",null)' in s and 'dialog.getButton(-3).setOnClickListener' in s and 'setPositiveButton("Назад к переводу",null)' in s,
 'web search fallback from catalog error': '"Поиск в интернете" to {webSongSearch(title,artist,true)}' in s,
}
for k,v in checks.items():print(('PASS' if v else 'FAIL')+' '+k)
assert all(checks.values())
