#!/usr/bin/env python3
"""Clear partial waveforms if metadata changes before the decoder completes."""
from pathlib import Path
import sys
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:120],s.count(a));p.write_text(s.replace(a,b))
p=src/'WaveDiskCache.kt'
edit(p,'fun readOrDecode(c:Context,u:Uri,onPreview:((FloatArray,Int)->Unit)?=null):FloatArray?{','fun readOrDecode(c:Context,u:Uri,onInvalidated:()->Unit={},onPreview:((FloatArray,Int)->Unit)?=null):FloatArray?{')
edit(p,'''        val dir=File(c.cacheDir,"wave-v1").apply{mkdirs()}''','''        fun sourceChanged():Boolean{
            if(Thread.currentThread().isInterrupted)return false
            val changed=fingerprint(c,u)!=key
            if(Thread.currentThread().isInterrupted)return false
            if(changed)onInvalidated()
            return changed
        }
        val dir=File(c.cacheDir,"wave-v1").apply{mkdirs()}''')
edit(p,'if(Thread.currentThread().isInterrupted||fingerprint(c,u)!=key||Thread.currentThread().isInterrupted)return null','if(sourceChanged()||Thread.currentThread().isInterrupted)return null')
edit(p,'''        val value=WaveReader.read(c,u,onPreview)?:return null
        // Do not publish a completed result for a source that changed mid-decode.
        if(Thread.currentThread().isInterrupted||value.size!=160||fingerprint(c,u)!=key||Thread.currentThread().isInterrupted)return null''','''        // Even incomplete/failed decodes may already have published a preview.
        // Revalidate metadata regardless of decoder outcome, unless cancelled.
        var changed=false
        val value=try{WaveReader.read(c,u,onPreview)}finally{changed=sourceChanged()}
        if(changed||Thread.currentThread().isInterrupted||value==null||value.size!=160)return null''')
p=src/'MainActivity.kt'
edit(p,'''            val result=runCatching{WaveDiskCache.readOrDecode(app,Uri.parse(uri)){values,ready->''','''            var invalidated=false
            val result=runCatching{WaveDiskCache.readOrDecode(app,Uri.parse(uri),onInvalidated={invalidated=true;mailbox.take()}){values,ready->''')
edit(p,'''                    else{waveFailures++;waveRetryAt=android.os.SystemClock.elapsedRealtime()+5000L;if(waveFailures<2){waveKey=null;waveDecodeGate.reset()}}''','''                    else{if(invalidated)bar.setWaveform(null);waveFailures++;waveRetryAt=android.os.SystemClock.elapsedRealtime()+5000L;if(waveFailures<2){waveKey=null;waveDecodeGate.reset()}}''')
