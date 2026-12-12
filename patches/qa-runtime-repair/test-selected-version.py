from pathlib import Path
import sys
s=(Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt').read_text()
vosk=s.split('    private fun recognizeLyrics(',1)[1].split('    private data class TaggedMp3Request',1)[0]
whisper=s.split('    private fun recognizeWhisper(',1)[1].split('    private fun neuralStudio(',1)[0]
legacy=s.split('else "Найти синхронный текст (онлайн)")',1)[1].split('});maybeAutoLyrics(t)',1)[0]
for label,section in [('Vosk',vosk),('Whisper',whisper)]:
 assert 'val original=t;' in section, label
 assert 'Uri.parse(original.uri)' in section, label
assert 'recognizeWhisperQuality(t,original,' in whisper
assert 'findLyricsForTrack(t)' in legacy and 'target.lyrics=' not in legacy and 'TimeStretch.lyrics(' not in legacy
print('PASS: selected-version source for both recognizers and reviewed online result')
