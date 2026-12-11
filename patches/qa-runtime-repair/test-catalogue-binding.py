from pathlib import Path
import sys

src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
lookup=(src/'LyricsLookup.kt').read_text()
bulk=(src/'LibraryLyricsPlan.kt').read_text()
request=lookup.split('    private fun request(',1)[1].split('    internal fun row(',1)[0]
assert request.index('LyricRequestPlan.checkCooldown()') < request.index('.openConnection()')
assert 'if(code==429) LyricRequestPlan.rememberRateLimit(c.getHeaderField("Retry-After"))' in request
assert 'LyricsMatch.chooseEquivalentTimed(q,seconds,candidates(rows),rows.map{it.synced})' in lookup
assert 'exact(q,durationSeconds,rows)!=null' in lookup
assert 'if(found.incomplete)null else exact(q,durationSeconds,found.rows)' in lookup
automatic=lookup.split('    fun automatic(',1)[1].split('    fun fetch(',1)[0]
assert 'return AutomaticResult(r,listOf(r))' not in automatic
assert 'seed=listOf(r)' in automatic and 'collect(q,durationSeconds,false,budget,seed,failure)' in automatic
assert 'LyricsMatch.chooseEquivalentTimed(q,kotlin.math.round(duration/1000.0).toLong(),matches,rows.map{it.timed})' in bulk
assert 't.id==t.group&&t.ratio==null' in bulk
print('PASS identical-timing selection bound to manual, automatic and bulk lookup with existing safety gates')
