"""Preserve a uniquely measured new suffix at adjacent Whisper window edges."""
from pathlib import Path
import sys

root=Path(sys.argv[1])
p=root/'app/src/main/java/app/remix/player/WhisperSegments.kt'
s=p.read_text()
(root/'tests/PreviousWhisperSegments.kt').write_text(s.replace('object WhisperSegments','object PreviousWhisperSegments',1))
def edit(old,new):
    global s
    assert s.count(old)==1,(old[:90],s.count(old))
    s=s.replace(old,new)
edit('private fun trimSharedPrefix(previous:Segment,next:Segment):Segment {','private fun trimSharedPrefix(previous:Segment,next:Segment,minShared:Int=1):Segment {')
edit('(minOf(a.size,b.size-1) downTo 1).firstOrNull{k->','(minOf(a.size,b.size-1) downTo minShared).firstOrNull{k->')
edit('        for(c in all.sortedWith','        val rejectedEdges=ArrayList<Candidate>()\n        for(c in all.sortedWith')
edit('            // If a broad hypothesis collides with two retained lines, do not collapse them.','''            else if(duplicates.isEmpty()&&!c.owned&&validWords(c.segment))rejectedEdges.add(c)
            // If a broad hypothesis collides with two retained lines, do not collapse them.''')
edit('        val result=mutableListOf<Candidate>()','''        // An edge hypothesis may repeat the end of the previous window but also
        // contain a new suffix. Keep it only with two measured matching words,
        // a single owned overlapping line from the preceding window, and no
        // temporal collision. Never manufacture timestamps or prefer text alone.
        for(c in rejectedEdges){
            checkCancelled()
            val overlaps=nearby(byStart,c.segment).asSequence().filter{overlap(c.segment,it.segment)>0}.take(2).toList()
            val prior=overlaps.singleOrNull()?:continue
            if(!prior.owned||prior.window+1!=c.window||prior.segment.startMs>c.segment.startMs)continue
            val suffix=trimSharedPrefix(prior.segment,c.segment,minShared=2)
            if(suffix===c.segment||suffix.startMs<prior.segment.endMs||suffix.startMs>=suffix.endMs)continue
            if(byStart.containsKey(suffix.startMs)||nearby(byStart,suffix).any{overlap(suffix,it.segment)>0})continue
            add(c.copy(segment=suffix,key=identity(suffix)))
        }
        val result=mutableListOf<Candidate>()''')
p.write_text(s)
