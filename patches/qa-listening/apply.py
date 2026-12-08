from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
base = Path(__file__).parent
root = Path(sys.argv[1])
src = root / 'app/src/main/java/app/remix/player'

def edit(path, old, new):
    s = path.read_text()
    assert s.count(old) == 1, (path, old[:90])
    path.write_text(s.replace(old, new))

def span(path, start, end, new):
    s = path.read_text()
    a = s.index(start)
    b = s.index(end, a)
    edit(path, s[a:b], new)

shutil.copyfile(base/'ClipPcm.kt', src/'ClipPcm.kt')
p = src/'OnlineAudioRecognition.kt'
edit(p, 'var pcm=ByteArray(0)\n            var written=0', 'var clip:ClipPcm?=null')
edit(p, 'if(written>0&&', 'if((clip?.frames?:0)>0&&')
edit(p, 'if(pcm.size!=44+newRate*CLIP_SECONDS*2)pcm=ByteArray(44+newRate*CLIP_SECONDS*2)', 'if(clip==null||rate!=newRate||channels!=newChannels)clip=ClipPcm(newRate,newChannels,CLIP_SECONDS)')
span(p, '                for(i in skip until frames)', '            }\n            val end=', '                clip?.append(b,frames-skip)\n')
edit(p, 'while(written<rate*CLIP_SECONDS*2)', 'while(clip?.full!=true)')
edit(p, 'while(!outputEnded&&(rate==0||written<rate*CLIP_SECONDS*2))','while(!outputEnded&&clip?.full!=true)')
edit(p, '            if(rate<=0||written<rate*2)', '''            val captured=clip?:throw IOException("Нет звука во фрагменте")
            val written=captured.finish()
            val pcm=captured.wav
            if(rate<=0||written<rate*2)''')

# All tone processing has already finished when the preset controls only pitch or tempo.
p = src/'EffectRender.kt'
edit(p, 'StemCore.header(out,count);val dsp=Dsp(44100,2);', '''StemCore.header(out,count)
                if(!AudioPassPolicy.needsEffects(preset.bass,preset.room,preset.pan,preset.drive,preset.muffled)){
                    PcmBlockCopy.copy(input,out,count,0){n->notify(75+(n*25/count).toInt())}
                }else{
                val dsp=Dsp(44100,2);''')
edit(p, '            }};notify(100)', '                }\n            }};notify(100)')
# Speed-only presets also have no pitch resampling.
edit(p, '                var written=0L', '''                if(virtualRate==44100){
                    PcmBlockCopy.copy(input,out,frames,0){n->notify((n*25/frames).toInt())}
                }else{
                var written=0L''')
edit(p, '            }}\n            stages.forEachIndexed', '                }\n            }}\n            stages.forEachIndexed')

# Keep the existing transport and editing shortcuts and add lyrics to the same studio row.
ns = '{http://schemas.android.com/apk/res/android}'
for path in (root/'app/src/main/res/layout').glob('*pulse_widget*.xml'):
    original=path.read_text()
    # The visible preview and live resource use the same style for adjacent shortcuts.
    queue=next((line for line in original.splitlines() if '@+id/widget_queue"' in line and '<TextView ' in line),None)
    if queue:
        lyrics=queue.replace('@+id/widget_queue"', '@+id/widget_lyrics"').replace('android:text="Очередь"', 'android:text="Текст"').replace('android:contentDescription="Очередь"','android:contentDescription="Открыть текст текущей песни"')
        path.write_text(original.replace(queue, lyrics+'\n'+queue))
        assert ET.parse(path).find(".//*[@"+ns+"id='@+id/widget_lyrics']") is not None
p=src/'PulseWidget.kt'
edit(p, '            v.setOnClickPendingIntent(R.id.widget_queue,open("queue"))', '''            v.setOnClickPendingIntent(R.id.widget_queue,open("queue"))
            v.setOnClickPendingIntent(R.id.widget_lyrics,open("lyrics"))
            v.setTextColor(R.id.widget_lyrics,textColor)
            v.setInt(R.id.widget_lyrics,"setBackgroundResource",chips[config.palette])''')

p=src/'MainActivity.kt'
edit(p, '{fragmentSearch()});body.addView(label("Сначала включите композицию.",14,muted))','{fragmentSearch()});body.addView(label("Можно искать по знакомым словам даже без включённой песни.",14,muted))')
edit(p, 'body.addView(label(if(raw.isBlank())"LRC или TXT · текст сохраняется на устройстве." else "Текст сохранён. Синхронизация по желанию.",15,muted))','if(raw.isNotBlank())body.addView(label("Текст без таймкодов",15,muted))')

# A comparison dialog outlives queue navigation, including away-and-back on the same URI.
edit(p, 'private fun compareQuality(t:Track){val ranked=',
     'private fun compareQuality(t:Track){val openedFor=currentSeekTarget();val group=t.group;val ranked=')
edit(p, 'val selected=ranked[i].first;val current=current();if(current!=null&&current.group==selected.group)switchVersion(current,selected)else start(selected)',
     '''val selected=ranked[i].first
            if(openedFor==null || currentSeekTarget()!=openedFor || current()?.uri!=t.uri ||
                libraryIndex.get(t.uri)?.group!=group || libraryIndex.get(selected.uri)?.group!=group){
                toast("Песня или группа уже изменилась")
            }else switchVersion(t,selected)''')

# Keep a reviewed subtitle draft open until a successful durable save.
import subprocess
subprocess.run([sys.executable, str(base/'fix-draft-save.py'), str(root)], check=True)

# Recover measured novel words at a discarded adjacent-window edge.
subprocess.run([sys.executable, str(base/'fix-whisper-edge.py'), str(root)], check=True)

# Independent QA: current cue, clock-safe and deadline-safe audio handoff, bilingual SRT pairs.
for script in ('fix-fragment-actions.py','fix-overlap-clock.py','fix-overlap-deadline.py','fix-srt.py'):
    subprocess.run([sys.executable,str(base/script),str(root)],check=True)
