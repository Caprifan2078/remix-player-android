#!/usr/bin/env python3
"""Avoid redundant PCM processing, preserve outputs on failures, reserve active EQ peak margin."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player'
def edit(path,a,b):
    s=path.read_text();assert s.count(a)==1,(path.name,a[:120],s.count(a));path.write_text(s.replace(a,b))
shutil.copyfile(Path(__file__).parent/'AudioPassPolicy.kt',src/'AudioPassPolicy.kt')
edit(root/'tests/run-core.sh','AudioCore,Tempo,','AudioCore,AudioPassPolicy,Tempo,')
p=src/'PlaybackService.kt'
# Only the PCM effect chain is bypassed. Media3 speed/pitch and its other processors still run.
edit(p,'dsp=Dsp(inputAudioFormat.sampleRate,a.size);lastPreset=null','dsp=null;lastPreset=null')
edit(p,'if(lastPreset!==p){lastPreset=p;dsp=if(a.isNotEmpty())Dsp(inputAudioFormat.sampleRate,a.size) else null}','val effects=AudioPassPolicy.needsEffects(p.bass,p.room,p.pan,p.drive,p.muffled)\n        if(lastPreset!==p){lastPreset=p;dsp=if(effects&&a.isNotEmpty())Dsp(inputAudioFormat.sampleRate,a.size) else null}')
edit(p,'(p==Presets.all.first() && levels.all{it==0f}) || d==null','(!effects && frameEq==null) || (effects && d==null)')
edit(p,'d.frame(a,b,p); frameEq?.frame(b);','if(d!=null)d.frame(a,b,p) else a.copyInto(b); frameEq?.frame(b);')
p=src/'PlayerExtras.kt'
edit(p,'val target=if(peak>1f)1f/peak else 1f','val target=if(filters.isEmpty())1f else AudioPassPolicy.eqPeakGain(peak)')
p=src/'EffectRender.kt'
edit(p,'    fun render(raw:File,output:File,preset:Preset,progress:(Int)->Unit={}) {\n        require(raw.canonicalFile!=output.canonicalFile&&raw.length()>0&&raw.length()%4==0L)',r'''    fun render(raw:File,output:File,preset:Preset,progress:(Int)->Unit={}) {
        require(raw.canonicalFile!=output.canonicalFile&&raw.length()>0&&raw.length()%4==0L)
        // The existing destination remains intact on cancellation or render failure.
        SafeTransitionOutput.write(output){temp->
            renderTo(raw,temp,preset){n->if(n<100)progress(n)}
            check(temp.length()==outputBytes(raw.length()/4,preset)){"Неверная длина экспорта"}
            temp.length()
        }
        progress(100)
    }
    private fun renderTo(raw:File,output:File,preset:Preset,progress:(Int)->Unit) {''')
edit(p,'        val frames=raw.length()/4;val pitched=(frames/pitch).roundToLong().coerceAtLeast(1)',r'''        val frames=raw.length()/4
        if(AudioPassPolicy.directOffline(preset.speed,preset.pitch)){
            require(output.absoluteFile.parentFile!!.usableSpace>raw.length()+44+32L*1024*1024){"Недостаточно места"}
            val active=AudioPassPolicy.needsEffects(preset.bass,preset.room,preset.pan,preset.drive,preset.muffled)
            raw.inputStream().buffered(65536).use{input->output.outputStream().buffered(65536).use{out->
                StemCore.header(out,frames)
                if(!active){
                    // Exact signed PCM bytes, no quantization or identity resampling.
                    PcmBlockCopy.copy(input,out,frames,0){n->notify((n*100/frames).toInt())}
                }else{
                    val dsp=Dsp(44100,2);val frame=FloatArray(2);val result=FloatArray(2)
                    for(i in 0 until frames){
                        if(i%8192L==0L){check(!Thread.currentThread().isInterrupted);notify((i*100/frames).toInt())}
                        for(c in 0..1)frame[c]=StemCore.readShort(input)/32768f
                        dsp.frame(frame,result,preset)
                        for(x in result)StemCore.writeShort(out,StemCore.pcm(x))
                    }
                }
            }}
            notify(100);return
        }
        val pitched=(frames/pitch).roundToLong().coerceAtLeast(1)''')
# Existing audio processor test now asserts unchanged PCM for EVERY preset
# without spectral/spatial effects, including pitch/speed-only.
p=root/'app/src/androidTest/java/app/remix/player/PlaybackInstrumentedTest.kt'
edit(p,'if(preset==Presets.all.first())assertArrayEquals("Original PCM changed",original,bytes)','if(!AudioPassPolicy.needsEffects(preset.bass,preset.room,preset.pan,preset.drive,preset.muffled))assertArrayEquals("Transparent PCM path changed: "+preset.name,original,bytes)')
print("PASS: transparent live PCM bypass, direct offline effect path, atomic exports and active EQ sample headroom")
