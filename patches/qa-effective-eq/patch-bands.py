#!/usr/bin/env python3
"""Only realizable EQ bands affect attenuation and live filter state."""
from pathlib import Path
import sys
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text()
    assert s.count(a)==1,(p,a[:120],s.count(a))
    p.write_text(s.replace(a,b))
p=src/'PlayerExtras.kt'
edit(p,'private val filters=EqualizerSettings.frequencies.zip(levels).filter{(f,g)->f<rate*.45&&g!=0f}.map','private val activeBands=EqualizerSettings.frequencies.zip(levels).filter{(f,g)->f<rate*.45&&g!=0f}\n    private val filters=activeBands.map')
edit(p,'private val headroom=10.0.pow(-levels.maxOrNull()!!.coerceAtLeast(0f)/20.0)','private val headroom=10.0.pow(-(activeBands.maxOfOrNull{it.second}?:0f).coerceAtLeast(0f)/20.0)')
p=src/'SmoothEqualizer.kt'
edit(p,'private var levels:List<Float>?=null','private var levels:List<Float>?=null\n    private var requested:List<Float>?=null')
edit(p,'if(levels==next||remaining>0)return\n        val filter=if(next.any{it!=0f})GraphicEq(rate,scratch.size,next)else null','if(requested==next||remaining>0)return\n        val effective=next.mapIndexed{i,gain->if(EqualizerSettings.frequencies[i]<rate*.45)gain else 0f}\n        requested=next\n        if(levels==effective)return\n        val filter=if(effective.any{it!=0f})GraphicEq(rate,scratch.size,effective)else null')
edit(p,'current=filter;levels=next','current=filter;levels=effective')
print("PASS: effective EQ bands only, preserve filter state and dry path")
