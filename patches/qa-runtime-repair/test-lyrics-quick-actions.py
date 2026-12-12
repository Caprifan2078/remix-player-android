from pathlib import Path
import sys

text=(Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt').read_text()
screen=text.split('private fun lyricFallback(',1)[1].split('private fun canRecognizeMissingLyrics',1)[0]
assert 'fragmentSearch(listOf(q.artist,q.title)' in screen
assert 'webSongSearch(q.title,q.artist,true)' in screen
assert 'editLyrics(t)' in screen and 'importLyricFile(t)' in screen
assert '"Поиск в приложении" to {fragmentSearch(listOf(artist,title)' in text
assert 'Найти готовые тайминги онлайн"){findLyricsForTrack(t)}' in text
assert 'Быстрая синхронизация · один проход"){autoSyncKnownLyrics(t,true)}' in text
assert 'Обычная синхронизация · может быть дольше"){autoSyncKnownLyrics(t)}' in text
fast=text.split('private fun runAutoSyncKnownLyrics(',1)[1].split('private fun ',1)[0]
assert 'WhisperLocal.transcribeFast' in fast and 'alternate=if(stem!=null)' in fast and 'sufficient={fast||it.wordLevel}' in fast
test=(Path(sys.argv[1])/'app/src/androidTest/java/app/remix/player/MixerLyricsUiAcceptanceTest.kt').read_text()
section=test.split('@Test fun plainLyricsExposeOneTapAutomaticSync()',1)[1].split('    @Test ',1)[0]
assert 'button("Найти готовые тайминги онлайн")' in section
assert 'button("Быстрая синхронизация · один проход")' in section
assert 'button("Обычная синхронизация · может быть дольше")' in section
print('PASS: fast and full sync remain selectable; catalogue fallback offers in-app and browser search')
