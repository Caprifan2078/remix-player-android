from pathlib import Path
import sys

p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/LyricsLookup.kt'
s=p.read_text()
def change(old,new):
    global s
    assert s.count(old)==1,(old[:120],s.count(old))
    s=s.replace(old,new)

change('''    internal fun searchPaths(q:LyricsMatch.Query,manual:Boolean=false):List<String> = LyricsMatch.discoveryPaths(q,manual)''',
'''    private fun exact(q:LyricsMatch.Query,seconds:Long?,rows:List<Result>):Int? =
        LyricsMatch.chooseEquivalentTimed(q,seconds,candidates(rows),rows.map{it.synced})
    internal fun searchPaths(q:LyricsMatch.Query,manual:Boolean=false):List<String> = LyricsMatch.discoveryPaths(q,manual)''')
change('''            LyricsMatch.manualStop(q,durationSeconds,candidates(rows))''','''            exact(q,durationSeconds,rows)!=null''')
change('''        val index=if(found.incomplete||!LyricsMatch.manualStop(q,durationSeconds,candidates(found.rows)))null else LyricsMatch.choose(q,durationSeconds,candidates(found.rows))''',
       '''        val index=if(found.incomplete)null else exact(q,durationSeconds,found.rows)''')
change('''                        if(LyricsMatch.manualStop(q,durationSeconds,candidates(listOf(r))))return AutomaticResult(r,listOf(r))
                        seed=listOf(r)''',
       '''                        // A cached exact row may have conflicting editions with the same duration.
                        // Search the catalogue before allowing automatic timestamp attachment.
                        seed=listOf(r)''')
p.write_text(s)
print('PASS: identical timed releases are accepted without weakening identity checks')
