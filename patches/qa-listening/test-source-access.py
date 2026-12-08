"""Compile the actual generated picker callback using a simulated Android provider and UI."""
from pathlib import Path
import subprocess,sys,tempfile
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
s=(src/'MainActivity.kt').read_text();a=s.index('    private val picker=registerForActivityResult(ActivityResultContracts.OpenMultipleDocuments())');b=s.index('    private var exportSource:',a)
code=s[a:b].split('    private fun inspectAudioSource(',1)[0].replace('private val picker=','val picker=',1)
harness=r'''package app.remix.player
import java.io.*
private data class Uri(val value:String){override fun toString()=value;val lastPathSegment get()=value}
private object Intent{const val FLAG_GRANT_READ_URI_PERMISSION=1}
private object ActivityResultContracts{class OpenMultipleDocuments}
private object R{object style{const val RemixAlert=0}}
private object android{object provider{object OpenableColumns{const val DISPLAY_NAME="name"}};object app{object AlertDialog{class Builder(val host:Host,style:Int){fun setTitle(s:String)=this;fun setMessage(s:String)=apply{host.message=s};fun setPositiveButton(s:String,f:Any?)=this;fun show(){host.dialogs++}}}}}
private class Cursor(val name:String):Closeable{fun moveToFirst()=true;fun getString(i:Int)=name;override fun close(){}}
private class Resolver{
    val calls=mutableListOf<String>();val opened=mutableListOf<String>();val closed=mutableListOf<String>();val granted=mutableSetOf<String>();var queryFails=false
    fun openInputStream(uri:Uri):InputStream? {val id=uri.value;opened.add(id);return when(id){"missing"->throw FileNotFoundException();"denied"->throw SecurityException();"io"->throw IOException();"null"->null;else->object:ByteArrayInputStream(if(id=="empty")byteArrayOf() else byteArrayOf(3,4)){override fun close(){closed.add(id);super.close()}}}}
    fun takePersistableUriPermission(uri:Uri,flags:Int){check(flags==1);calls.add(uri.value);if(uri.value=="grant")throw SecurityException();granted.add(uri.value)}
    fun query(uri:Uri,columns:Array<String>,a:Any?,b:Any?,c:Any?):Cursor{if(queryFails)error("metadata provider failed");return Cursor(uri.value+".mp3")}
}
private class MediaMetadataRetriever{var id="";fun setDataSource(h:Host,u:Uri){id=u.value;if(id=="no-tags"||id=="empty")error("no metadata")};fun extractMetadata(key:Int):String?=null;fun release(){};companion object{const val METADATA_KEY_TITLE=1;const val METADATA_KEY_ARTIST=2;const val METADATA_KEY_ALBUM=3}}
private data class Track(val uri:String,val title:String,val artist:String,var group:String,val album:String="",val folder:String="",val lyrics:String="",val favorite:Boolean=false)
private object GroupEdit{fun importRoot(target:String?,id:String,group:(String)->String?)=target?.let(group)?:id}
private class Executor{fun execute(f:()->Unit){f()}}
private class Host{
    val tracks=mutableListOf<Track>();var addingTo:String?=null;var isDestroyed=false;var isFinishing=false;val io=Executor();val contentResolver=Resolver();val libraryIndex get()=tracks.associateBy{it.uri};var saves=0;var renders=0;var message="";var dialogs=0
    fun toast(s:String){message=s};fun save(){saves++};fun render(){renders++};fun runOnUiThread(f:()->Unit){f()};fun registerForActivityResult(c:ActivityResultContracts.OpenMultipleDocuments,callback:(List<Uri>)->Unit)=callback
@@CODE@@
    fun choose(vararg ids:String){picker(ids.map(::Uri))}
}
fun main(){
    val old=Track("existing","Manual title","Artist","existing",lyrics="saved lyrics",favorite=true)
    run{val h=Host();h.tracks.add(old);h.choose("existing","existing");check(h.contentResolver.granted.contains("existing")){"existing audio discarded before permission renewal"};check(h.tracks.single()===old&&h.saves==0);check(h.contentResolver.calls==listOf("existing"))}
    run{val h=Host();h.tracks.add(old);h.addingTo="existing";h.choose("existing","valid","empty","missing","denied","io","grant","null","no-tags","valid");check(h.tracks.map{it.uri}==listOf("existing","valid","no-tags"));check(h.tracks.all{it.group=="existing"});check(h.tracks.first()===old);check(h.saves==1&&h.dialogs==1);check(h.contentResolver.calls==listOf("existing","valid","grant","no-tags"));check(h.contentResolver.closed==listOf("existing","valid","empty","grant","no-tags"));check(listOf("Файл пуст","Нет доступа","Ошибка чтения","Не удалось сохранить разрешение","Не удалось открыть источник").all{it in h.message})}
    run{val h=Host();h.contentResolver.queryFails=true;h.choose("valid");check(h.tracks.single().title=="Аудио"&&h.saves==1)}
    run{val h=Host();h.choose("empty","missing","denied","io","grant","null");check(h.tracks.isEmpty()&&h.saves==0&&h.dialogs==1)}
    run{val h=Host();h.isDestroyed=true;h.choose("valid");check(h.tracks.isEmpty()&&h.saves==0&&h.dialogs==0)}
    run{val h=Host();h.isFinishing=true;h.choose("valid");check(h.tracks.isEmpty()&&h.saves==0&&h.dialogs==0)}
    run{val h=Host();h.addingTo="existing";h.choose();check(h.addingTo==null&&h.saves==0&&h.contentResolver.calls.isEmpty())}
    println("PASS 7 generated import callback groups: regrant, mixed import, metadata fallback, failed-only, destroyed/finishing, cancelled selection")
}
'''.replace('@@CODE@@',code)
with tempfile.TemporaryDirectory() as d:
    f=Path(d)/'PickerTest.kt';f.write_text(harness);jar=Path(d)/'test.jar'
    files=[str(src/'AudioSourceCheck.kt')] if (src/'AudioSourceCheck.kt').exists() else []
    subprocess.run(['kotlinc',*files,str(f),'-nowarn','-include-runtime','-d',str(jar)],check=True)
    subprocess.run(['java','-Dfile.encoding=UTF-8','-jar',str(jar)],check=True)
