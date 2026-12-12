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
    def shortcut(name):
        return next(line for line in original.splitlines()
                    if f'@+id/widget_{name}"' in line and '<TextView ' in line)
    queue = shortcut('queue')
    editor = shortcut('edit')
    lyrics = queue.replace('widget_queue"', 'widget_lyrics"').replace(
        'android:text="Очередь"', 'android:text="Текст"').replace(
        'android:contentDescription="Очередь"', 'android:contentDescription="Открыть текст текущей песни"')
    effect = editor.replace('android:text="Правка"', 'android:text="Эффект"').replace(
        'android:contentDescription="Правка"', 'android:contentDescription="Настроить эффект звучания"')
    effect = effect.replace(' android:layout_marginEnd="3dp"', '')
    layout = original.replace(editor+'\n','').replace(queue, '\n'.join((lyrics, queue, effect)))
    path.write_text(layout)
    assert ET.parse(path).find(".//*[@"+ns+"id='@+id/widget_lyrics']") is not None
p=src/'PulseWidget.kt'
edit(p, '            v.setOnClickPendingIntent(R.id.widget_queue,open("queue"))', '''            v.setOnClickPendingIntent(R.id.widget_queue,open("queue"))
            v.setOnClickPendingIntent(R.id.widget_lyrics,open("lyrics"))
            for(id in intArrayOf(R.id.widget_lyrics,R.id.widget_queue,R.id.widget_edit)){
                v.setTextColor(id,textColor)
                v.setInt(id,"setBackgroundResource",chips[config.palette])
            }''')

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

import subprocess
subprocess.run([sys.executable,str(base/'design/apply.py'),str(root)],check=True)

# Keep a reviewed subtitle draft open until a successful durable save.
import subprocess
subprocess.run([sys.executable, str(base/'fix-draft-save.py'), str(root)], check=True)

# Recover measured novel words at a discarded adjacent-window edge.
subprocess.run([sys.executable, str(base/'fix-whisper-edge.py'), str(root)], check=True)

# Independent QA: current cue, clock-safe and deadline-safe audio handoff, bilingual SRT pairs.
for script in ('fix-fragment-actions.py','fix-overlap-clock.py','fix-overlap-deadline.py','fix-srt.py'):
    subprocess.run([sys.executable,str(base/script),str(root)],check=True)

# Restore translations using playback-equivalent lyrics and preserve timing-only edits.
subprocess.run([sys.executable,str(base.parent/'qa-translation-continuity'/'fix-translation.py'),str(root)],check=True)

# Preserve typed search queries through recognition, and bound cancelled network work.
for script in ('fix-fragment-draft.py','fix-fragment-queue.py'):
    subprocess.run([sys.executable,str(base/script),str(root)],check=True)

# Renew read permission for selected existing files; report unreadable audio without altering sources.
subprocess.run([sys.executable,str(base/'fix-source-access.py'),str(root)],check=True)

# Device feedback: interrupt native inference, keep search and translation review safe.
for script in ('apply.py','fix-search.py'):
    subprocess.run([sys.executable,str(base.parent/'qa-device-feedback'/script),str(root)],check=True)

# Mobile feedback: auto language, separate model downloads, quick sync and exact artwork hiding.
mobile=base.parent/'qa-mobile-media'
subprocess.run([sys.executable,str(mobile/'apply.py'),str(root)],check=True)
target=root/'app/src/androidTest/java/app/remix/player/MobileMediaAcceptanceTest.kt'
target.parent.mkdir(parents=True,exist_ok=True)
shutil.copyfile(mobile/'MobileMediaAcceptanceTest.kt',target)

# Runtime repair from the exact accepted generated source and reproduced failures.
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'apply.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'hash-during-decode.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'block-mono-input.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'reuse-whisper-window.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'protect-export-dest.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'guard-export-target.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'cache-catalogue-scan.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'retain-scan-progress.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'resume-catalogue-scan.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'persist-catalogue-scan.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'reuse-resumed-catalogue-memo.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'lyrics-quick-actions.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'extra-lyrics-source.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'translation-context-markers.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'translation-original-context.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'auto-playing-lyrics.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'catalogue-identical-timings.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'recognize-selected-version.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'fast-missing-lyrics.py'),str(root)],check=True)
subprocess.run([sys.executable,str(base.parent/'qa-runtime-repair'/'fast-recognition-recovery.py'),str(root)],check=True)
