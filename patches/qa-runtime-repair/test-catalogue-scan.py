from pathlib import Path
import sys

text=(Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt').read_text()
scan=text.split('    private fun scanLibraryLyrics(){',1)[1].split('    private fun reviewCatalogueScan(',1)[0]
work=text.split('    private fun <T> stemWork(',1)[1].split('    private val picker=',1)[0]
assert 'val memo=previousMemo?:CatalogueLookupMemo<LyricsLookup.AutomaticResult>({!it.incomplete}' in scan
assert 'memo.getOrLoad(t.title,t.artist,seconds)' in scan
assert 'memo.awaitRequestSlot({android.os.SystemClock.elapsedRealtime()},{Thread.sleep(it)})' in scan
assert 'LyricsMatch.query(title,artist).let{it.title to it.artist}' in scan
assert 'LibraryLyricsPlan.propose(t,duration,found.suggestions' in scan
assert 'if(!reported)reviewCatalogueScan(CatalogueScan(rows.toList()' in scan
assert 'for((i,t) in snapshots.withIndex().drop(rows.size))' in scan
assert '} finally {' in scan and 'if(rows.isNotEmpty()&&(rows.size%5!=0||!checkpointOk))' in scan
assert 'checkpointSaved.set(checkpointOk)' in scan and 'if(checkpointSaved.get())' in scan
assert 'continueCatalogueScan(pending,completed,report.memo)' in text
assert 'report.rows.dropLast(1)' in text
assert 'rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)snapshots else null' in scan
assert 'LibraryLyricsPlan.canApply(r,catalogueSnapshot(live))' in text
assert 'report->reported=true;reviewCatalogueScan(report)' in scan
assert 'workGate.finish(ticket)' in work and 'render();finished()' in work
assert 'live.lyrics=' not in scan and 'saveLibrary(' not in scan
print('PASS: bounded reuse, independent proposal and partial review without auto-saving')
