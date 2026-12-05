#!/usr/bin/env python3
"""Host PCM regression on exact generated production EQ and processor code.
Media3 buffer boundary is stubbed; actual Android instrumentation is separate.
"""
from pathlib import Path
import subprocess,sys,tempfile
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
base=Path(__file__).parent
p=(src/'PlaybackService.kt').read_text(); p=p[p.index('@UnstableApi\nclass RemixProcessor'):p.index('/** Keep normal Media3 policy')]
e=(src/'PlayerExtras.kt').read_text(); start=e.index('object EqualizerSettings');end=e.index('\n}',e.index('class GraphicEq'))+2
core=(src/'AudioCore.kt').read_text(); first=core[:core.index('data class Lyric')]; orbit=core[core.index('class SpatialOrbit'):]; orbit=orbit[:orbit.index('\n}')+2]
with tempfile.TemporaryDirectory() as td:
    d=Path(td)
    (d/'Actual.kt').write_text('package app.remix.player\nimport java.nio.*\nimport kotlin.math.*\n'+e[start:end]+'\n'+p)
    (d/'Core.kt').write_text(first+'\n'+orbit+'\n')
    files=[d/'Actual.kt',d/'Core.kt',src/'AudioPassPolicy.kt',base/'EqHostTest.kt']
    if (src/'SmoothEqualizer.kt').exists():files.append(src/'SmoothEqualizer.kt')
    subprocess.run(['kotlinc',*map(str,files),'-include-runtime','-d',str(d/'eq.jar')],check=True)
    subprocess.run(['java','-jar',str(d/'eq.jar')],check=True)
