from pathlib import Path
import sys
s=(Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt').read_text()
choices=s.split('    private fun recognizeMissingLyrics(',1)[1].split('    private fun reviewSubtitleDraft(',1)[0]
run=s.split('    private fun runRecognizeMissingLyrics(',1)[1].split('    private fun ',1)[0]
assert 'может пропустить слова' in choices
assert 'beginRecognizeMissingLyrics(t,revision,knownText,true)' in choices
assert 'beginRecognizeMissingLyrics(t,revision,knownText,false)' in choices
assert 'runRecognizeMissingLyrics(track,lyricRevision(track),knownText,fast)' in choices
assert 'if(fast)WhisperLocal.transcribeFast' in run
assert 'Быстрое распознавание · один проход' in run and 'Нет результата с вокала · пробуем микс' in run
assert 'alternate=if(stem!=null)' in run and 'sufficient={if(fast)hasWords(it)' in run
assert 'lyricSearchCurrent(t,revision)' in run and 'rawLyrics(t)!=before' in run
print('PASS: missing-lyrics speed mode selectable, one pass, and revision-guarded')
