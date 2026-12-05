#!/usr/bin/env python3
"""Reject completed waveform results when provider metadata changes mid-operation."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/WaveDiskCache.kt'
s=p.read_text()
def replace(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b)
replace('        val key=fingerprint(c,u)?:return WaveReader.read(c,u,onPreview)','        if(Thread.currentThread().isInterrupted)return null\n        val key=fingerprint(c,u)?:return WaveReader.read(c,u,onPreview)?.takeUnless{Thread.currentThread().isInterrupted}')
replace('            if(cached!=null){file.setLastModified(System.currentTimeMillis());return cached}', '''            if(cached!=null){
                // The provider may replace the same URI while the cache file is being read.
                if(Thread.currentThread().isInterrupted||fingerprint(c,u)!=key||Thread.currentThread().isInterrupted)return null
                file.setLastModified(System.currentTimeMillis());return cached
            }''')
replace('        if(Thread.currentThread().isInterrupted||value.size!=160||fingerprint(c,u)!=key)return value','''        // Do not publish a completed result for a source that changed mid-decode.
        if(Thread.currentThread().isInterrupted||value.size!=160||fingerprint(c,u)!=key||Thread.currentThread().isInterrupted)return null''')
p.write_text(s)
