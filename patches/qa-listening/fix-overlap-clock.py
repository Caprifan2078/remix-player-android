"""Avoid an early decoder release and an extra seek after a completed blend."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/LiveOverlap.kt'
s=p.read_text()
def replace(old,new):
    global s
    assert s.count(old)==1,(old[:90],s.count(old))
    s=s.replace(old,new)
replace('        val now=SystemClock.elapsedRealtime()\n        if(autoPending){autoPending=false;handoff()}','        if(autoPending){autoPending=false;handoff()}\n        // Handoff may read the clock again; sample the tick time after it starts.\n        val now=SystemClock.elapsedRealtime()')
replace('if(now-blendSince>=80){abort(false);return false}','''if(now-blendSince>=80){
                        // The aligned primary now owns playback. Do not flush its decoder
                        // just to chase a small residual preview drift after the blend.
                        heardIntro.clear();abort(false);return false
                    }''')
p.write_text(s)
