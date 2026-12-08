"""Exercise the generated save/shift/restore bindings with simulated storage boundaries."""
from pathlib import Path
import subprocess,sys,tempfile
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
code=(src/'MainActivity.kt').read_text()
key=next(line for line in code.splitlines() if 'private fun translationKey(' in line)
carry=code.split('    private fun carryTranslation(',1)[1].split('    private fun translationVisibility(',1)[0]
save=code.split('    private fun saveLyricTiming(',1)[1].split('    /** Re-time',1)[0]
shift=code.split('    private fun shiftLyricsDialog(',1)[1].split('    override fun onCreate(',1)[0]
shift=shift.split('if(delta!=0L)',1)[1].split(';dialog.dismiss();render()',1)[0]
restore=next(line for line in code.splitlines() if 'val translations=linkedMapOf<String,List<String>>()' in line).split('val raw=',1)[1].split(';val arr=',1)[0]
p=(src/'PortableSettings.kt').read_text();p=p[p.index('    fun translationInput('):p.index('    data class PresetsMerge')]
harness='''package app.remix.player
private const val MODE_PRIVATE=0
private data class Track(val uri:String,var lyrics:String,val group:String=uri,val tempoRatio:Double?=null)
private class JSONArray(val rows:List<String>){override fun toString()=rows.joinToString("\\u0000")}
private class Prefs {
    val values=mutableMapOf<String,Any>()
    fun contains(k:String)=values.containsKey(k)
    fun getBoolean(k:String,default:Boolean)=(values[k]?:default) as Boolean
    fun edit()=Editor()
    inner class Editor {
        val pending=mutableMapOf<String,Any>()
        fun putString(k:String,v:String)=apply{pending[k]=v}
        fun putBoolean(k:String,v:Boolean)=apply{pending[k]=v}
        fun apply(){values.putAll(pending)}
    }
}
private class Host {
    val before="[00:10.000]Первая\\n[00:20.000]Вторая"
    val track=Track("song",before)
    val libraryIndex=mutableMapOf(track.uri to track)
    val translations=Prefs();val ui=Prefs()
    var disk=before;var mode=0;var renders=0;var writes=0
    fun getSharedPreferences(name:String,mode:Int)=if(name=="translations")translations else ui
    fun rawLyrics(t:Track)=t.lyrics
    fun lyricSearchCurrent(t:Track,revision:Any?)=revision==1
    fun saveLibrary(sync:Boolean):Boolean {check(sync);writes++;if(mode==2)throw java.io.IOException("disk");if(mode==1)return false;disk=track.lyrics;return true}
    fun reindex(){};fun render(){renders++};fun toast(s:String){}
    @@KEY@@
    fun translated(t:Track,raw:String):List<String> =(translations.values[translationKey(t,raw)] as? String)?.split('\\u0000')?:emptyList()
    fun put(raw:String,rows:List<String>){translations.values[translationKey(track,raw)]=JSONArray(rows).toString()}
    fun get(raw:String)=translated(track,raw)
    fun hide(raw:String,value:Any){ui.values["hide_"+translationKey(track,raw)]=value}
    fun hidden(raw:String)=ui.values["hide_"+translationKey(track,raw)]
    private fun carryTranslation(@@CARRY@@
    private fun saveLyricTiming(@@SAVE@@
    fun save(raw:String,revision:Any?=1)=saveLyricTiming(track,revision,before,raw)
    fun shift(delta:Long){val target=track;val raw=rawLyrics(target);if(delta!=0L)@@SHIFT@@}
}
private fun restore(entries:List<Track>,groups:List<Int>,i:Int):String{val t=entries[i];return @@RESTORE@@}
fun main(){
    val rows=listOf("First (manual)","Second")
    fun fresh()=Host().apply{put(before,rows);hide(before,true)}
    run{val h=fresh();h.shift(1000);val after=h.track.lyrics;check(after==h.disk&&after!=h.before&&h.get(after)==rows&&h.get(h.before)==rows&&h.hidden(after)==true)}
    run{val h=fresh();val after=LyricDocument.shift(h.before,1000);h.put(after,listOf("Already","Saved"));h.shift(1000);check(h.get(after)==listOf("Already","Saved"))}
    run{val h=fresh();val after=LyricDocument.shift(h.before,1000);h.hide(after,false);h.shift(1000);check(h.get(after)==rows&&h.hidden(after)==false)}
    run{val h=fresh();val after=LyricDocument.shift(h.before,1000);h.hide(h.before,"corrupt");h.shift(1000);check(h.get(after)==rows&&h.hidden(after)==null)}
    for(mode in 1..2){val h=fresh();val after=LyricDocument.shift(h.before,1000);h.mode=mode;check(runCatching{h.shift(1000)}.isFailure);check(h.track.lyrics==h.before&&h.disk==h.before&&h.get(after).isEmpty())}
    run{val h=fresh();val after=LyricDocument.shift(h.before,1000);check(h.save(after));check(h.get(after)==rows&&h.hidden(after)==true)}
    for(mode in 1..2){val h=fresh();val after=LyricDocument.shift(h.before,1000);h.mode=mode;check(!h.save(after));check(h.get(after).isEmpty()&&h.track.lyrics==h.before&&h.disk==h.before)}
    run{val h=fresh();val after=h.before.replace("Вторая","Новая");check(h.save(after));check(h.get(after).isEmpty()&&h.get(h.before)==rows)}
    run{val h=fresh();val after=LyricDocument.shift(h.before,1000);check(!h.save(after,2));check(h.writes==0&&h.get(after).isEmpty())}
    run{val h=fresh();h.shift(0);check(h.writes==0&&h.track.lyrics==h.before)}
    for(original in listOf("[00:10]Первая\\n[00:20]Вторая","Вступление\\n[00:10]Куплет")){
        val own=LyricDocument.plain(original);val entries=listOf(Track("o",original),Track("r",own,"o",1.25));val raw=LyricVersionCache().resolve("r","o",1.25,own,original).raw
        check(restore(entries,listOf(0,0),1)==raw);check(PortableSettings.validateTranslation(raw,PortableSettings.translationInput(raw)))
    }
    println("PASS: 14 generated shift/save/restore binding scenarios; rollback, retry safety, old/new translation keys, visibility and corrupt preference")
}
'''.replace('@@KEY@@',key).replace('@@CARRY@@',carry).replace('@@SAVE@@',save).replace('@@SHIFT@@',shift).replace('@@RESTORE@@',restore)
with tempfile.TemporaryDirectory() as d:
    tmp=Path(d); (tmp/'Binding.kt').write_text(harness);(tmp/'PortableSettings.kt').write_text('package app.remix.player\nobject PortableSettings {\n'+p+'}\n')
    jar=tmp/'test.jar';deps=['AudioCore','WordLyrics','LyricDocument','LyricVersionCache','TimeStretch','StemCore','TranslationContinuity']
    subprocess.run(['kotlinc',*[str(src/(n+'.kt')) for n in deps],str(tmp/'Binding.kt'),str(tmp/'PortableSettings.kt'),'-include-runtime','-d',str(jar)],check=True)
    subprocess.run(['java','-Xmx256m','-jar',str(jar)],check=True)
