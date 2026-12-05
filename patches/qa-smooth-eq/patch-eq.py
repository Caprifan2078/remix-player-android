#!/usr/bin/env python3
"""Bounded filter-bank crossfade for live EQ edits; keep dry PCM bypass."""
from pathlib import Path
import sys, shutil
root=Path(sys.argv[1]); src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text(); assert s.count(a)==1,(p,a,s.count(a));p.write_text(s.replace(a,b))
shutil.copyfile(Path(__file__).parent/'SmoothEqualizer.kt',src/'SmoothEqualizer.kt')
p=src/'PlaybackService.kt'
edit(p,'private var eq:GraphicEq?=null;private var eqLevels:List<Float>?=null','private var eq:SmoothEqualizer?=null')
edit(p,'dsp=null;lastPreset=null;eqLevels=null;eq=null;fadingDsp=null','dsp=null;lastPreset=null;eq=SmoothEqualizer(inputAudioFormat.sampleRate,a.size);fadingDsp=null')
edit(p,'val levels=EqualizerSettings.get();if(eqLevels!=levels&&a.isNotEmpty()){eqLevels=levels;eq=GraphicEq(inputAudioFormat.sampleRate,a.size,levels)}\n        val d=dsp;val frameEq=eq?.takeIf{levels.any{it!=0f}}','eq?.select(EqualizerSettings.get())\n        val d=dsp;val frameEq=eq?.takeIf{it.active}')
p=root/'app/src/androidTest/java/app/remix/player/PlaybackInstrumentedTest.kt'
edit(p,'    @Test fun onnxRuntimeIdentityInference(){',r'''    @Test fun liveEqualizerTransitionsPreservePcmEndpoints(){
        val p=RemixProcessor();val original=Presets.active;val settings=EqualizerSettings.get()
        val flat=List(10){0f};val boosted=List(10){12f}
        try{
            Presets.active=Presets.all.first();EqualizerSettings.set(flat)
            for(rate in listOf(8000,44100,48000,96000)){
                p.configure(androidx.media3.common.audio.AudioProcessor.AudioFormat(rate,2,androidx.media3.common.C.ENCODING_PCM_16BIT));p.flush()
                fun block(n:Int):ShortArray{
                    val b=java.nio.ByteBuffer.allocateDirect(n*4).order(java.nio.ByteOrder.nativeOrder())
                    repeat(n){b.putShort(12000.toShort());b.putShort((-6000).toShort())};b.flip();p.queueInput(b)
                    val out=p.getOutput().order(java.nio.ByteOrder.nativeOrder());assertEquals(n*4,out.remaining());return ShortArray(n*2){out.short}
                }
                assertEquals(12000,block(64)[0].toInt())
                EqualizerSettings.set(boosted);val entering=block(1)
                assertArrayEquals(shortArrayOf(12000,-6000),entering)
                // A new edit during a ramp cannot restart it at the wet endpoint.
                EqualizerSettings.set(flat);val mid=block(1)
                assertTrue(kotlin.math.abs(mid[0].toInt()-12000)<500)
                block(rate/100);block(rate/100+1)
                assertTrue(block(128).withIndex().all{(i,x)->x.toInt()==if(i%2==0)12000 else -6000})
            }
        }finally{p.reset();Presets.active=original;EqualizerSettings.set(settings)}
    }
    @Test fun onnxRuntimeIdentityInference(){''')
print('PASS: bounded smooth live EQ transitions, dry PCM bypass and actual processor regression')
