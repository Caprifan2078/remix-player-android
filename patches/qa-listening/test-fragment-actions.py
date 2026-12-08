"""Exercise the exact generated fragment dialog binding with simulated view/player state."""
from pathlib import Path
import subprocess,sys,tempfile
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
s=(src/'MainActivity.kt').read_text().split('    private fun fragmentSearch(',1)[1].split('    private fun editSavedTranslation(',1)[0]
code=s[s.index('        val track=current()'):s.index('            panel.addView(btn("Взять слова из 10 секунд песни")')]+ '        }\n'
harness='''package app.remix.player

private data class Item(val mediaId:String)
private class Player(var currentPosition:Long=0,var currentMediaItem:Item?=Item("song"))
private data class Track(val uri:String,var raw:String)
private object MixerSession {var active=false}
private class Phrase {var words="";fun setText(s:String){words=s};fun length()=words.length;fun setSelection(i:Int){check(i==words.length)}}
private data class Action(val label:String,val click:()->Unit)
private class Panel {val actions=mutableListOf<Action>();fun addView(a:Action){actions.add(a)}}
private class Host {
    var track:Track?=Track("song","[00:05.000]First line\\n[00:12.000]Second line")
    var controller:Player?=Player()
    var epoch=10L
    var message=""
    fun current()=track?.takeIf{it.uri==controller?.currentMediaItem?.mediaId}
    fun currentSeekTarget()=controller?.currentMediaItem?.mediaId?.let{PlayerUiSafety.Target(MixerSession.active,it,epoch)}
    fun rawLyrics(t:Track)=t.raw
    fun toast(s:String){message=s}
    fun btn(s:String,action:()->Unit)=Action(s,action)
    fun open():Pair<Panel,Phrase>{
        val panel=Panel();val phrase=Phrase()
        @@CODE@@
        return panel to phrase
    }
}
fun main(){
    fun host(ms:Long):Host {MixerSession.active=false;return Host().apply{controller!!.currentPosition=ms}}
    fun action(panel:Panel)=panel.actions.singleOrNull{it.label=="Вставить текущую строку субтитров"}?:error("missing insertion action during instrumental intro")
    run{val h=host(0);val(p,f)=h.open();val a=action(p);a.click();check(f.words.isEmpty()&&h.message.isNotEmpty());h.controller!!.currentPosition=6000;a.click();check(f.words=="First line")}
    run{val h=host(6000);val(p,f)=h.open();h.track!!.raw="[00:05.000]Corrected line";action(p).click();check(f.words=="Corrected line"){"stale lyric snapshot ${f.words}"}}
    run{val h=host(6000);val(p,f)=h.open();h.controller!!.currentPosition=12500;action(p).click();check(f.words=="Second line")}
    run{val h=host(6000);val(p,f)=h.open();h.epoch+=2;action(p).click();check(f.words.isEmpty()&&h.message.isNotEmpty()){ "away-and-back accepted stale dialog" }}
    run{val h=host(6000);val(p,f)=h.open();h.controller!!.currentMediaItem=Item("other");action(p).click();check(f.words.isEmpty()&&h.message.isNotEmpty())}
    run{val h=host(6000);val(p,f)=h.open();MixerSession.active=true;action(p).click();check(f.words.isEmpty()&&h.message.isNotEmpty())}
    run{val h=host(6000);val(p,f)=h.open();h.controller=null;action(p).click();check(f.words.isEmpty()&&h.message.isNotEmpty())}
    run{val h=host(6000);val(p,f)=h.open();h.track=null;action(p).click();check(f.words.isEmpty()&&h.message.isNotEmpty())}
    run{val h=host(6000);val(p,f)=h.open();h.controller!!.currentPosition=23000;action(p).click();check(f.words.isEmpty()&&h.message.isNotEmpty())}
    run{val h=host(6000);val(p,f)=h.open();h.track!!.raw="[00:05.000]<00:05.000>Новая <00:05.500>строка";action(p).click();check(f.words=="Новая строка")}
    run{val h=host(6000);val(p,f)=h.open();h.track!!.raw="[offset:+2000]\\n[00:05.000]Shifted";action(p).click();check(f.words.isEmpty());h.controller!!.currentPosition=7000;action(p).click();check(f.words=="Shifted")}
    println("PASS: 11 fragment action scenarios: before cue, fresh text, moving position, away-and-back, wrong track, mixer, missing player/library, stale timestamp, word markers, LRC offset")
}
'''.replace('@@CODE@@',code)
with tempfile.TemporaryDirectory() as d:
    source=Path(d)/'FragmentAction.kt';source.write_text(harness);jar=Path(d)/'test.jar'
    subprocess.run(['kotlinc',*[str(src/(n+'.kt')) for n in ('AudioCore','WordLyrics','PlayerUiSafety')],str(source),'-include-runtime','-d',str(jar)],check=True)
    subprocess.run(['java','-Dfile.encoding=UTF-8','-jar',str(jar)],check=True)
