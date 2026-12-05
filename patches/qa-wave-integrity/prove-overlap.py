#!/usr/bin/env python3
"""Certify repeated PCM peaks with a bounded recent-frame history."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/WaveBins.kt'
s=p.read_text()
def replace(a,b):
    global s
    assert s.count(a)==1,(a[:120],s.count(a))
    s=s.replace(a,b)
replace('    private var end=0L','''    // Bound proof of repeated timestamps to the latest 8192 contiguous frame peaks.
    // The waveform records absolute peaks, not the original signed/channel samples.
    private val recent=FloatArray(8192)
    private var historyStart=0L
    private var end=0L''')
a=s.index('            // Repeated timestamps');b=s.index('            buffer.position(',a)
s=s[:a]+'''            // A gap starts a new contiguous history; older repeats are unverifiable.
            if(frame>end)historyStart=frame
            var peak=peaks[index]
            val samples=n*channels
            if(floatPcm){
                val scratch=floats?:FloatArray(8192).also{floats=it}
                floatView!!.get(scratch,0,samples)
                var k=0
                for(f in 0 until n){
                    var value=0f
                    repeat(channels){val v=abs(scratch[k++]);if(!v.isFinite())value=Float.NaN else if(v>value)value=v.coerceAtMost(1f)}
                    if(accept(frame+f,value,index)&&value>peak)peak=value
                }
            }else{
                val scratch=shorts?:ShortArray(8192).also{shorts=it}
                shortView!!.get(scratch,0,samples)
                var k=0
                if(frame>=end){
                    // New contiguous frames need no overlap comparison. Keep the same
                    // exact normalized history and reduce peak only once per chunk.
                    var highest=0
                    var slot=frame.toInt() and (recent.size-1)
                    for(f in 0 until n){
                        var value=0
                        when(channels){
                            1->value=abs(scratch[k++].toInt())
                            2->value=maxOf(abs(scratch[k++].toInt()),abs(scratch[k++].toInt()))
                            else->repeat(channels){val v=abs(scratch[k++].toInt());if(v>value)value=v}
                        }
                        recent[slot]=value/32768f
                        slot=(slot+1) and (recent.size-1)
                        if(value>highest)highest=value
                    }
                    peak=maxOf(peak,highest/32768f)
                }else{
                    for(f in 0 until n){
                        var value=0
                        repeat(channels){val v=abs(scratch[k++].toInt());if(v>value)value=v}
                        val normalized=value/32768f
                        if(accept(frame+f,normalized,index)&&normalized>peak)peak=normalized
                    }
                }
            }
'''+s[b:]
replace('end=maxOf(end,next);frame=next;remaining-=n','end=maxOf(end,next);historyStart=maxOf(historyStart,end-recent.size);frame=next;remaining-=n')
replace('    private fun full(i:Int):Boolean {','''    private fun accept(frame:Long,value:Float,index:Int):Boolean{
        val slot=frame.toInt() and (recent.size-1)
        if(!value.isFinite())invalid[index]=true
        if(frame<end){
            if(frame<historyStart||recent[slot]!=value)invalid[index]=true
            return false // Never overwrite the first observed frame or count it twice.
        }
        recent[slot]=value
        return true
    }
    private fun full(i:Int):Boolean {''')
p.write_text(s)
