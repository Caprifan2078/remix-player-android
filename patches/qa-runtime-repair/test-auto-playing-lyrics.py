from pathlib import Path
import sys

s=(Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt').read_text()
assert 'getBoolean("auto_lyrics_playing",false)&&autoLyricsEnabled()' in s
assert 'if(!active&&p?.isPlaying==true&&autoPlayingLyricsEnabled())current()?.let{maybeAutoLyrics(it)}' in s
assert 'Аудио не отправляется' in s or 'аудио не отправляется' in s
assert 'только пока приложение открыто' in s or 'Пока приложение открыто' in s
lookup=s.split('private fun maybeAutoLyrics(',1)[1].split('private fun editLyrics(',1)[0]
assert 'subtitleRequestKey(target)!=ticket.key)&&autoLyricAttempted[attemptKey]==Long.MAX_VALUE)autoLyricAttempted.remove(attemptKey)' in lookup
assert 'LyricsLookup.automatic(title,artist,seconds)' in lookup
assert 'WhisperLocal.transcribe' not in lookup
assert 'lyricSearchCurrent(target,revision)' in lookup and 'rawLyrics(target).isBlank()' in lookup
print('PASS: opt-in foreground search; stale request retry; no automatic audio inference')
