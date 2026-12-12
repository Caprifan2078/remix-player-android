from pathlib import Path
import sys
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
ui=(src/'MainActivity.kt').read_text();impl=(src/'ExtraLyrics.kt').read_text()
assert 'askExtraLyrics(t,revision,title,artist)' in ui
results=ui.split('    private fun showLyricSearchResults(',1)[1].split('    private fun lyricDurationGreen(',1)[0]
assert 'dialog.dismiss();askExtraLyrics(t,revision,title,artist)' in results
assert 'askExtraLyrics(t,rev,title,artist)' in ui
assert 'error is LyricRequestPlan.HttpFailure&&error.status==429' in ui
assert 'Сервис lyrics.ovh получит название и исполнителя; аудиофайл не отправляется' in ui
assert 'LyricsLookup.Result(q.title,"",0,null,raw)' in ui
assert 'LyricsMatch.alternateProviderQuery(q)' in ui and 'ExtraLyrics.lookupFirst(candidates)' in ui
matcher=(src/'LyricsMatch.kt').read_text()
assert 'fun alternateProviderQuery(q:Query):Query?' in matcher and 'key(candidate.artist)==key(q.artist)' in matcher and 'key(candidate.title)==key(q.title)' in matcher
assert 'candidates.distinct().take(2)' in impl
assert 'manualLyricGeneration!=request||cancelled.get()' in ui
assert 'c.instanceFollowRedirects=false' in impl and 'if(total>262144)' in impl
assert 'lyrics.ovh' in ui and 'previewLyricResult(t,revision,' in ui
print('PASS: alternate source disclosure, cancellation, plain-only manual review and bounded request')
