"""Keep the current-lyric action live and bind audio requests to a playback epoch."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def replace(old,new):
    global s
    assert s.count(old)==1,(old[:90],s.count(old))
    s=s.replace(old,new)
replace('''        val track=current()
        fun position():Long? {
            val p=controller?:return null
            return p.currentPosition.takeIf { track!=null && p.currentMediaItem?.mediaId==track.uri && current()?.uri==track.uri && !MixerSession.active }
        }
        if(track!=null&&!MixerSession.active){
            val cues=Lrc.parse(rawLyrics(track))
            fun currentPhrase():String? {
                val ms=position()?:return null
                val cue=cues.getOrNull(Lrc.current(cues,ms))?:return null''','''        val track=current()
        val openedFor=currentSeekTarget()
        fun position():Long? {
            val p=controller?:return null
            return p.currentPosition.takeIf { track!=null && openedFor!=null && !openedFor.mixer && currentSeekTarget()==openedFor && p.currentMediaItem?.mediaId==track.uri && current()?.uri==track.uri && !MixerSession.active }
        }
        if(track!=null&&!MixerSession.active){
            fun currentPhrase():String? {
                val ms=position()?:return null
                val live=current()?.takeIf{it.uri==track.uri}?:return null
                val cues=Lrc.parse(rawLyrics(live))
                val cue=cues.getOrNull(Lrc.current(cues,ms))?:return null''')
replace('            if(currentPhrase()!=null)panel.addView(btn("Вставить текущую строку субтитров"){','            panel.addView(btn("Вставить текущую строку субтитров"){')
p.write_text(s)
