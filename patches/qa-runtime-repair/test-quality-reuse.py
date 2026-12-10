from pathlib import Path
import subprocess, sys, tempfile
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
s=(src/'WhisperLocal.kt').read_text()
ui=(src/'MainActivity.kt').read_text()
assert 'val options=comparisonOptions(info)' in ui
assert 'spec !in comparisonOptions(fresh)' in ui
assert 'WhisperLocal.isStaged(this,it)' in ui
method=s[s.index('    private fun <T> withQualityWeights'):s.index('    private fun whisperWorkerCount')]
prefix='''import java.io.File
class Context(val filesDir:File)
object WhisperModelSpec {
 data class Model(val id:String,val size:Long,val sha:String)
 val models=mutableListOf<Model>()
 fun musicOptions(current:Model,ram:Long,low:Boolean,storage:Long)=models
}
object VerifiedDownload {
 fun matches(f:File,sha:String)=f.readText()==sha
}
object WhisperDownload {
 var downloads=0
 fun fetchDetailed(spec:WhisperModelSpec.Model,tmp:File,status:(Long,String)->Unit){ downloads++; tmp.writeText(spec.sha); status(spec.size,"ok") }
}
object WorkProgress {fun download(id:String,bytes:Long,size:Long,stage:String)="download"}
object Harness {
 var available=true
 lateinit var current:WhisperModelSpec.Model
 fun installed(c:Context)=current
 fun checkMemory(c:Context,s:WhisperModelSpec.Model){}
 fun stagedModel(c:Context,s:WhisperModelSpec.Model)=File(c.filesDir,"staged-"+s.id)
 fun isStaged(c:Context,s:WhisperModelSpec.Model)=stagedModel(c,s).let{it.isFile&&it.length()==s.size}
'''
suffix='''
 fun run(c:Context,s:WhisperModelSpec.Model,work:(File)->String)=withQualityWeights(c,s,"en",{},work)
}
fun main(){
 val dir=java.nio.file.Files.createTempDirectory("quality-reuse").toFile(); val c=Context(dir)
 val spec=WhisperModelSpec.Model("test",4,"good"); WhisperModelSpec.models.add(spec); Harness.current=spec
 val staged=File(dir,"staged-test");staged.writeText("good")
 check(Harness.run(c,spec){it.readText()}=="good");check(WhisperDownload.downloads==0);check(staged.readText()=="good")
 staged.writeText("evil");check(Harness.run(c,spec){it.readText()}=="good");check(WhisperDownload.downloads==1);check(staged.readText()=="evil")
 staged.delete();check(Harness.run(c,spec){it.readText()}=="good");check(WhisperDownload.downloads==2)
 staged.writeText("good");Thread.currentThread().interrupt();var cancelled=false
 try{Harness.run(c,spec){error("cancelled model must not run")}}catch(e:IllegalStateException){cancelled=true}finally{Thread.interrupted()}
 check(cancelled);check(WhisperDownload.downloads==2)
 println("PASS: verified staged reuse, corruption fallback, missing fallback, cancellation")
}
'''
with tempfile.TemporaryDirectory() as d:
 f=Path(d)/'Test.kt';f.write_text(prefix+method+suffix)
 subprocess.run(['kotlinc',str(f),'-include-runtime','-d',str(Path(d)/'test.jar')],check=True)
 subprocess.run(['java','-jar',str(Path(d)/'test.jar')],check=True)
