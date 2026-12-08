"""Compile the actual generated save method and dialog binding with simulated storage/UI boundaries."""
from pathlib import Path
import subprocess, sys, tempfile

src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
code=(src/'MainActivity.kt').read_text()
save=code.split('    private fun saveLyricTiming(',1)[1].split('    /** Re-time',1)[0]
review=code.split('    private fun reviewSubtitleDraft(',1)[1].split('    private fun runRecognizeMissingLyrics(',1)[0]
positive=next(line for line in review.splitlines() if '.setPositiveButton("Сохранить субтитры"' in line)
binding=review.split('        dialog.show()\n',1)[1].split('        val list = dialog.listView',1)[0]
harness='''package app.remix.player

private object android { object app { object AlertDialog { const val BUTTON_POSITIVE=-1 } } }
private class Button(var text: String) {
    var click: () -> Unit = {}
    fun setOnClickListener(action: () -> Unit) { click=action }
}
private class Dialog(label:String, action: ((Any?,Int)->Unit)?) {
    var showing=false
    val button=Button(label)
    init { button.click={ action?.invoke(null,-1);dismiss() } }
    fun show(){showing=true}
    fun dismiss(){showing=false}
    fun getButton(id:Int):Button{check(id==-1);return button}
}
private class Builder {
    private var label=""
    private var action:((Any?,Int)->Unit)?=null
    fun setPositiveButton(label:String,action:((Any?,Int)->Unit)?):Builder{this.label=label;this.action=action;return this}
    fun create()=Dialog(label,action)
}
private data class Track(val uri:String,var lyrics:String)
private class Host {
    val track=Track("song","[00:02.000]<00:02.000>Война <00:02.500>и <00:03.000>мир")
    var stored=track.lyrics
    var current="song"
    var rev:Any?=1
    var mode=0
    var writes=0
    var renders=0
    var reindexes=0
    var message=""
    val libraryIndex=mutableMapOf(track.uri to track)
    fun rawLyrics(t:Track)=t.lyrics
    fun lyricSearchCurrent(t:Track,revision:Any?)=t.uri==current&&rev==revision
    fun saveLibrary(sync:Boolean):Boolean {check(sync);writes++;if(mode==2)throw java.io.IOException("disk error");if(mode==1)return false;stored=track.lyrics;return true}
    fun reindex(){reindexes++}
    fun render(){renders++}
    fun toast(s:String){message=s}
    // Storage continuity itself is tested by test-translation-binding.py.
    fun carryTranslation(t:Track,before:String,after:String){check(stored==t.lyrics&&after==stored&&mode==0)}
    private fun saveLyricTiming(@@SAVE@@
    fun open(draft:SubtitleDraft, before:String=track.lyrics):Dialog {
        val t=track;val revision=rev
        val builder=Builder()
        val dialog=builder
@@POSITIVE@@
            .create()
        dialog.show()
@@BINDING@@
        return dialog
    }
    fun direct(raw:String){saveLyricTiming(track,rev,track.lyrics,raw)}
}
fun main(){
    val initial="[00:02.000]<00:02.000>Война <00:02.500>и <00:03.000>мир"
    fun fixture():Pair<Host,SubtitleDraft>{val h=Host();val draft=SubtitleDraft(initial);draft.update(0,"Война и свет");return h to draft}
    run {
        val(h,d)=fixture();val dialog=h.open(d);h.mode=1;dialog.button.click()
        check(dialog.showing){"failed commit dismissed edited draft"}
        check(dialog.button.text=="Повторить"&&h.track.lyrics==initial&&h.stored==initial&&h.renders==0&&h.writes==1&&h.reindexes==1)
        check(d.text(0)=="Война и свет")
        h.mode=0;dialog.button.click();check(!dialog.showing&&h.stored==d.lrc()&&h.track.lyrics==d.lrc()&&h.writes==2&&h.renders==1)
    }
    run {val(h,d)=fixture();val dialog=h.open(d);h.mode=2;dialog.button.click();check(dialog.showing&&h.track.lyrics==initial&&h.stored==initial&&h.reindexes==1);h.mode=0;dialog.button.click();check(!dialog.showing&&h.stored==d.lrc())}
    run {val(h,d)=fixture();val dialog=h.open(d);h.current="other";dialog.button.click();check(dialog.showing&&h.writes==0&&h.stored==initial);h.current="song";dialog.button.click();check(!dialog.showing&&h.stored==d.lrc())}
    run {val(h,d)=fixture();val dialog=h.open(d);h.rev=2;dialog.button.click();check(dialog.showing&&h.writes==0&&h.stored==initial)}
    run {val(h,d)=fixture();val dialog=h.open(d);h.track.lyrics="[00:01.000]New";dialog.button.click();check(dialog.showing&&h.writes==0&&h.track.lyrics=="[00:01.000]New")}
    run {val(h,d)=fixture();val dialog=h.open(d);h.libraryIndex.clear();dialog.button.click();check(dialog.showing&&h.writes==0&&h.stored==initial)}
    run {val(h,d)=fixture();val dialog=h.open(d);dialog.button.click();check(!dialog.showing&&h.stored==d.lrc()&&h.renders==1)}
    run {val(h,d)=fixture();val dialog=h.open(d);dialog.dismiss();check(h.writes==0&&h.stored==initial)}
    run {val(h,_)=fixture();h.direct("different untimed text");check(h.writes==0&&h.stored==initial)}
    run {val(h,_)=fixture();h.direct("");check(h.writes==0&&h.stored==initial)}
    println("PASS: 10 scenarios; failed commit, exception, retry, stale target/revision, changed lyrics, removed track, successful save, cancel and invalid text")
}
'''.replace('@@SAVE@@',save).replace('@@POSITIVE@@',positive).replace('@@BINDING@@',binding)
with tempfile.TemporaryDirectory() as tmp:
    source=Path(tmp)/'DraftSave.kt'; source.write_text(harness)
    jar=Path(tmp)/'test.jar'
    dependencies=['AudioCore','WordLyrics','LyricDocument','LyricVersionCache','TimeStretch','StemCore','TimedLineEdit','SubtitleDraft']
    subprocess.run(['kotlinc',*[str(src/(n+'.kt')) for n in dependencies],str(source),'-include-runtime','-d',str(jar)],check=True)
    subprocess.run(['java','-jar',str(jar)],check=True)
