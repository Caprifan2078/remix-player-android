"""Run the actual recognition button and dismissal binding with fake Android/storage boundaries."""
from pathlib import Path
import subprocess,sys,tempfile
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
s=(src/'MainActivity.kt').read_text().split('    private fun fragmentSearch(',1)[1].split('    private fun editSavedTranslation(',1)[0]
start='            panel.addView(btn("Распознать 10 секунд"){'
click=start+s.split(start,1)[1].split('\n            })',1)[0]+'\n            })'
pre=s[s.index('        var recognitionTicket:'):s.index('        val track=current()')] if '        var recognitionTicket:' in s else ''
dismiss=next(l.strip() for l in s.splitlines() if 'dialog.setOnDismissListener' in l)
harness=r'''package app.remix.player
import java.io.File
private object View { const val GONE=8;const val VISIBLE=0 }
private object Color { const val WHITE=0xffffff }
private class Label(var text:String){var visibility=View.VISIBLE}
private class Button(val title:String,val click:()->Unit){var visibility=View.VISIBLE}
private class Panel {val children=mutableListOf<Any>();fun addView(v:Any){children.add(v)};fun removeAllViews(){children.clear()};fun action(s:String)=children.filterIsInstance<Button>().single{it.title==s}}
private class Phrase(var words:String){val text get()=words;fun setText(s:String){words=s};fun length()=words.length;fun setSelection(i:Int){check(i==words.length)}}
private class Dialog {var isShowing=true;var dismissed:(()->Unit)?=null;fun setOnDismissListener(f:()->Unit){dismissed=f};fun dismiss(){isShowing=false;dismissed?.invoke()}}
private class Job{fun cancel(interrupt:Boolean){}}
private class Worker{fun shutdownNow(){};fun close(){}}
private data class Track(val uri:String="song",val title:String="Song")
private object Uri {fun parse(s:String)=s;fun fromFile(f:File)=f.path}
private object TranscriptReuse {fun language(title:String, unused:Any?)="auto"}
private object OnlineAudioRecognition {var fail=false;var bytes=byteArrayOf(1,2,3);fun extractClip(host:Any,uri:String,start:Long):ByteArray {if(fail)error("decoder");bytes=byteArrayOf(1,2,3);return bytes}}
private object WhisperLocal {var available=true;var installed=true;var result="[00:01.000]Recognized words";var fail=false;fun installed(h:Any)=if(installed)"model" else null;fun transcribe(h:Any,file:String,unused:Any?,language:String,update:(String)->Unit):String {if(fail)error("model");return result}}
private class Host(initial:String){
    val dialog=Dialog();val panel=Panel();val phrase=Phrase(initial);val muted=0
    val cacheDir=kotlin.io.path.createTempDirectory("remix-fragment-").toFile()
    var currentTrack:Track?=Track();var valid=true;var modelDialogs=0;var reopened:String?=null;var message="";var failStart=false
    var workTicket:WorkGate.Ticket?=null;val workGate=WorkGate();val stemBusy get()=workGate.current()!=null
    var pending:(()->Unit)?=null
    fun current()=currentTrack;fun position():Long?=if(valid&&currentTrack?.uri=="song")1000L else null
    fun btn(s:String,action:()->Unit)=Button(s,action);fun label(s:String,size:Int,color:Int)=Label(s);fun column()=Panel()
    fun toast(s:String){message=s};fun updateWork(s:String){};fun whisperModelDialog(){modelDialogs++};fun fragmentSearch(s:String){reopened=s}
    fun <T> stemWork(status:String,work:()->T,discard:(T)->Unit={},finished:()->Unit={},success:(T)->Unit){
        if(failStart)return
        val t=workGate.begin(status){true}!!;workTicket=t
        pending={val result=if(!t.cancelled)runCatching(work)else Result.failure(InterruptedException());if(!t.cancelled)result.onSuccess(success).onFailure{toast(it.message?:"error")};workGate.finish(t){};workTicket=null;finished()}
    }
    fun complete(){val f=pending?:error("no pending work");pending=null;f()}
    fun open():Triple<Button,Panel?,Button?>{
        var generation=0;val job:Job?=null;val worker=Worker();val track=current()!!
@@PRE@@
@@CLICK@@
@@DISMISS@@
        return Triple(panel.action("Распознать 10 секунд"),@@RESULTS@@,@@STOP@@)
    }
}
fun main(){
    fun fixture(input:String="remembered phrase"):Host {WhisperLocal.available=true;WhisperLocal.installed=true;WhisperLocal.fail=false;WhisperLocal.result="[00:01.000]Recognized words";OnlineAudioRecognition.fail=false;return Host(input)}
    var checks=0
    fun verify(name:String,f:()->Unit){f();checks++;println("PASS $name")}
    verify("missing model keeps draft"){val h=fixture();try{val(b,_,_)=h.open();WhisperLocal.installed=false;b.click();check(h.modelDialogs==1&&h.dialog.isShowing&&h.phrase.words=="remembered phrase") {"model chooser dismissed typed query"}}finally{h.cacheDir.deleteRecursively()}}
    verify("unavailable model keeps draft"){val h=fixture();try{val(b,_,_)=h.open();WhisperLocal.available=false;b.click();check(h.modelDialogs==1&&h.dialog.isShowing&&h.phrase.words=="remembered phrase")}finally{h.cacheDir.deleteRecursively()}}
    verify("start rejected keeps draft"){val h=fixture();try{val(b,_,stop)=h.open();h.failStart=true;b.click();check(h.dialog.isShowing&&h.phrase.words=="remembered phrase"&&stop?.visibility!=View.VISIBLE)}finally{h.cacheDir.deleteRecursively()}}
    verify("decoder failure keeps draft"){val h=fixture();try{val(b,_,stop)=h.open();OnlineAudioRecognition.fail=true;b.click();h.complete();check(h.dialog.isShowing&&h.phrase.words=="remembered phrase"&&stop?.visibility!=View.VISIBLE);check(h.cacheDir.listFiles()!!.isEmpty())}finally{h.cacheDir.deleteRecursively()}}
    verify("model failure cleans temp and keeps draft"){val h=fixture();try{val(b,_,stop)=h.open();WhisperLocal.fail=true;b.click();h.complete();check(h.dialog.isShowing&&h.phrase.words=="remembered phrase"&&stop?.visibility!=View.VISIBLE);check(h.cacheDir.listFiles()!!.isEmpty()&&OnlineAudioRecognition.bytes.all{it==0.toByte()})}finally{h.cacheDir.deleteRecursively()}}
    verify("empty result keeps draft"){val h=fixture();try{val(b,_,_)=h.open();WhisperLocal.result="";b.click();h.complete();check(h.dialog.isShowing&&h.phrase.words=="remembered phrase"&&h.reopened==null)}finally{h.cacheDir.deleteRecursively()}}
    verify("success fills empty draft"){val h=fixture("");try{val(b,_,stop)=h.open();b.click();check(stop?.visibility==View.VISIBLE);h.complete();check(h.dialog.isShowing&&h.phrase.words=="Recognized words"&&stop?.visibility==View.GONE)}finally{h.cacheDir.deleteRecursively()}}
    verify("success does not overwrite existing draft"){val h=fixture();try{val(b,r,_)=h.open();b.click();h.complete();check(h.phrase.words=="remembered phrase");check(r!!.children.filterIsInstance<Label>().single().text=="Recognized words");r.action("Вставить распознанные слова").click();check(h.phrase.words=="Recognized words"&&r.children.isEmpty())}finally{h.cacheDir.deleteRecursively()}}
    verify("mid-flight user edits preserved"){val h=fixture("");try{val(b,r,_)=h.open();b.click();h.phrase.words="new input";h.complete();check(h.phrase.words=="new input"&&r!!.children.isNotEmpty())}finally{h.cacheDir.deleteRecursively()}}
    verify("stale playback result discarded"){val h=fixture();try{val(b,r,_)=h.open();b.click();h.valid=false;h.complete();check(h.phrase.words=="remembered phrase"&&r!!.children.isEmpty())}finally{h.cacheDir.deleteRecursively()}}
    verify("cancel preserves draft and permits retry"){val h=fixture();try{val(b,_,stop)=h.open();b.click();stop!!.click();check(h.workTicket!!.cancelled);h.complete();check(h.dialog.isShowing&&h.phrase.words=="remembered phrase"&&stop.visibility==View.GONE);b.click();h.complete();check(h.dialog.isShowing)}finally{h.cacheDir.deleteRecursively()}}
    verify("close cancels only owned work"){val h=fixture();try{val(b,_,_)=h.open();b.click();h.dialog.dismiss();check(h.workTicket!!.cancelled);h.complete();check(h.reopened==null)}finally{h.cacheDir.deleteRecursively()}}
    verify("close does not cancel unrelated operation"){val h=fixture();try{h.open();val other=h.workGate.begin("Other"){true}!!;h.dialog.dismiss();check(!other.cancelled);h.workGate.finish(other){}}finally{h.cacheDir.deleteRecursively()}}
    println("PASS $checks generated recognition UI scenarios")
}
'''.replace('@@PRE@@',pre).replace('@@CLICK@@',click).replace('@@DISMISS@@',dismiss).replace('@@RESULTS@@','recognized' if pre else 'null').replace('@@STOP@@','stopRecognition' if pre else 'null')
with tempfile.TemporaryDirectory() as d:
    source=Path(d)/'FragmentDraft.kt';source.write_text(harness);jar=Path(d)/'test.jar'
    subprocess.run(['kotlinc',*[str(src/(n+'.kt')) for n in ('AudioCore','WordLyrics','WorkGate')],str(source),'-nowarn','-include-runtime','-d',str(jar)],check=True)
    subprocess.run(['java','-Dfile.encoding=UTF-8','-jar',str(jar)],check=True)
