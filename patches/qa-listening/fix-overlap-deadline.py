"""Allow an already aligned 80ms blend to finish at the handoff deadline."""
from pathlib import Path
import sys
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
def edit(p,old,new):
    s=p.read_text();assert s.count(old)==1,(p.name,old[:90],s.count(old));p.write_text(s.replace(old,new))
p=src/'HandoffGuard.kt'
edit(p,'previewPlaying:Boolean,resynced:Boolean):Action {','previewPlaying:Boolean,resynced:Boolean,finishingBlend:Boolean=false):Action {')
edit(p,'        // A ready but stopped preview cannot carry the handoff while the primary is muted.','''        // The deadline bounds waiting/resync, not an already aligned 80ms blend.
        // Do not extend it when either decoder stalls or alignment is lost.
        if(finishingBlend&&aligned&&primaryPlaying&&previewPlaying)return Action.BLEND
        // A ready but stopped preview cannot carry the handoff while the primary is muted.''')
p=src/'LiveOverlap.kt'
edit(p,'correctItem&&main.isPlaying,p.isPlaying,resynced)','correctItem&&main.isPlaying,p.isPlaying,resynced,blendSince!=0L&&previewReady)')
