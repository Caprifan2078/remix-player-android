#!/usr/bin/env python3
"""Use a single source-validated background waveform cache, not a URI-only UI cache."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def replace(a,b,count=1):
    global s
    assert s.count(a)==count,(a,s.count(a))
    s=s.replace(a,b)
replace('    private val waveCache=android.util.LruCache<String,FloatArray>(64)\n','')
replace('waveCache.evictAll();','',2)
replace('        waveCache.get(t.uri)?.let{waveKey=t.uri;bar.setWaveform(it);return}\n','')
replace('if(result!=null){waveCache.put(uri,result);bar.setWaveform(result);','if(result!=null){bar.setWaveform(result);')
p.write_text(s)
