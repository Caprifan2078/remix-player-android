from pathlib import Path
import sys
root=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
stem=(root/'StemEngine.kt').read_text();whisper=(root/'WhisperLocal.kt').read_text()
assert 'decodeInternal(context,uri,raw,observe,null)' in stem
assert 'java.security.DigestOutputStream(fileOut,digest)' in stem
assert 'return written.buffered(65536).use{out->' in stem
assert 'require(raw.length()==frames*4L)' in stem
assert 'profile==null&&weights==model(c))decodedSha=StemEngine.decodeHashed' in whisper
assert '(if(tmp!=null&&!direct)decodedSha else TranscriptReuse.fingerprint(source))' in whisper
assert 'TranscriptReuse.Key(it,spec.sha,language,beam,stem!=null)' in whisper
assert (root.parents[4]/'androidTest/java/app/remix/player/WhisperDecodeDigestTest.kt').exists()
print('PASS: hash while writing only for private decoded mix; preserve stem and profile guards')
