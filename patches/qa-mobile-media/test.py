from pathlib import Path
import sys
r=Path(sys.argv[1]);s=r/'app/src/main/java/app/remix/player';a=(s/'MainActivity.kt').read_text();w=(s/'WhisperLocal.kt').read_text();t=(s/'LyricTranslation.kt').read_text();b=(r/'native/whisper/bridge.cpp').read_text();g=(r/'app/build.gradle.kts').read_text()
checks={'auto target default':'Авто → русский' in a,'bundled language ID':'language-id:17.0.6' in g,'local source detection':'LanguageIdentification.getClient()' in t,'stage model independently':'fun stageDownload(' in w and 'WhisperLocal.stageDownload(this,spec)' in a,'staged activation memory guard':'activate(c,stagedModel(c,spec))' in w,'NDK JNI attach':'#ifdef __ANDROID__' in b and 'AttachCurrentThread(&env,nullptr)' in b,'art hash block in both decode paths':a.count('isHiddenArtwork(bytes)')==2,'hide art action':'Скрыть эту обложку везде' in a,'reset art':'Вернуть скрытые обложки' in a,'stale artwork generation':a.count('generation==artworkGeneration')>=2}
for k,v in checks.items():print(('PASS' if v else 'FAIL')+' '+k)
assert all(checks.values())
