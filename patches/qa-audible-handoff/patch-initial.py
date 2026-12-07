#!/usr/bin/env python3
"""Do not promote a muted or unverified incoming decoder at the initial handoff."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/LiveOverlap.kt'
s=p.read_text()
a='''        handing=true;handoffAt=SystemClock.elapsedRealtime();blendSince=0L;resynced=false;main.volume=0f;p.volume=1f
        handoffTarget=OverlapCore.handoffPosition(p.currentPosition,p.duration);debug("handoff position="+handoffTarget);internalSeek=true;try{main.seekTo(to,handoffTarget)}finally{internalSeek=false}'''
b='''        // Decoder position is not proof of audible playback, especially after a mute/stall.
        val position=p.currentPosition;val duration=p.duration
        // A natural transition may have advanced the primary before this tick.
        val current=if(main.currentMediaItemIndex==to)main.currentPosition else 0L
        val observed=heardIntro.forwardTarget(fromId,toId,current,position)
        if(observed==null||duration<=0L||position>=duration||position-observed>150L||!p.volume.isFinite()||p.volume<=.05f){
            debug("initial handoff lacks recent audible intro");abort(true);return
        }
        handing=true;handoffAt=SystemClock.elapsedRealtime();blendSince=0L;resynced=false;main.volume=0f;p.volume=1f
        handoffTarget=observed;debug("handoff position="+handoffTarget);internalSeek=true;try{main.seekTo(to,handoffTarget)}finally{internalSeek=false}'''
assert s.count(a)==1
p.write_text(s.replace(a,b))
