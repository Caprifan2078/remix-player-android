package app.remix.player
import java.net.URI
fun main(){
 val mibQa39=1024L*1024
 check(WhisperModelSpec.recommendRussian(1024*mibQa39,false,8*1024*mibQa39,"tiny")==null)
 check(WhisperModelSpec.recommendRussian(2*1024*mibQa39,false,8*1024*mibQa39,"tiny")==null)
 check(WhisperModelSpec.recommendRussian(2700*mibQa39,false,8*1024*mibQa39,"tiny")?.id=="medium-q5_0")
 check(WhisperModelSpec.recommendRussian(8*1024*mibQa39,false,0,"base")==null)
 check(WhisperModelSpec.recommendRussian(8*1024*mibQa39,false,0,"small")==null)
 check(WhisperModelSpec.recommendRussian(8*1024*mibQa39,true,8*1024*mibQa39,null)==null)
 check(!WhisperModelSpec.DecodeProfile(1,false).directPcm)
 println("PASS: conservative Russian quality recommendation and diagnostic PCM default")
 for(m in WhisperModelSpec.models){
  check(m.fixedTemperature("ru",false)==(m.id=="base"))
  check(!m.fixedTemperature("ru",true)&&!m.fixedTemperature("en",false)&&!m.fixedTemperature("auto",false))
 }
 val speech=floatArrayOf(0.2f,-0.2f,0.2f,-0.2f)
 val original=speech.copyOf()
 check(WhisperModelSpec.emphasizeSpeech(speech,false)===speech)
 val shaped=WhisperModelSpec.emphasizeSpeech(speech,true)
 check(shaped.size==speech.size&&speech.contentEquals(original)&&kotlin.math.abs(shaped[1])>kotlin.math.abs(speech[1]))
 check(WhisperModelSpec.emphasizeSpeech(FloatArray(32){0.25f},true).all{it==0.25f})
 check(WhisperModelSpec.emphasizeSpeech(floatArrayOf(-1f,1f,-1f),true).all{kotlin.math.abs(it)<=0.980001f})
 check(runCatching{WhisperModelSpec.emphasizeSpeech(floatArrayOf(Float.NaN),true)}.isFailure)
 Thread.currentThread().interrupt()
 try{check(runCatching{WhisperModelSpec.emphasizeSpeech(speech,true)}.isFailure)}finally{Thread.interrupted()}
 println("PASS: QA37 emphasis bounds, sample count, cancellation and language-specific Base policy")
 var attempts=0;val waits=mutableListOf<Long>()
 check(ModelDnsRetry.run({waits.add(it)}){if(++attempts<3)throw java.net.UnknownHostException("test");42}==42)
 check(attempts==3&&waits==listOf(2000L,5000L))
 attempts=0;waits.clear()
 check(runCatching{ModelDnsRetry.run({waits.add(it)}){attempts++;throw java.net.UnknownHostException("test")}}.exceptionOrNull() is java.net.UnknownHostException)
 check(attempts==3&&waits.size==2)
 for(failure in listOf(IllegalArgumentException("checksum"),java.net.SocketTimeoutException("timeout"),javax.net.ssl.SSLException("tls"))){
  attempts=0;waits.clear();check(runCatching{ModelDnsRetry.run({waits.add(it)}){attempts++;throw failure}}.exceptionOrNull()===failure);check(attempts==1&&waits.isEmpty())
 }
 attempts=0;Thread.currentThread().interrupt()
 try{check(runCatching{ModelDnsRetry.run({error("no delay")}){attempts++}}.isFailure);check(attempts==0)}finally{Thread.interrupted()}
 attempts=0
 try{check(runCatching{ModelDnsRetry.run({throw InterruptedException()}){attempts++;throw java.net.UnknownHostException("test")}}.exceptionOrNull() is InterruptedException);check(attempts==1&&Thread.currentThread().isInterrupted)}finally{Thread.interrupted()}
 println("PASS DNS retries, exhaustion, no retry on integrity/TLS/timeout, cancellation before/during backoff")
 val mb=1024L*1024
 val min=ModelMemoryBudget.MIN_FREE
 val cases=listOf(
  Triple(1L,0L,false) to false,
  Triple(1L,-1L,false) to false,
  Triple(mb,min,true) to false,
  Triple(mb,64*mb-1,false) to false,
  Triple(mb,64*mb,false) to true,
  Triple(32*mb,128*mb-1,false) to false,
  Triple(32*mb,128*mb,false) to true,
  Triple(32*mb+1,min-1,false) to false,
  Triple(32*mb+1,min,false) to true,
  Triple(166*mb,min,true) to false,
  Triple(0L,min,false) to false,
  Triple(-1L,min,false) to false,
  Triple(Long.MAX_VALUE,min,false) to false
 )
 cases.forEachIndexed{i,(c,want)->check(ModelMemoryBudget.canStart(c.first,c.second,c.third)==want){"Memory case ${i+1}"}}
 for(spec in WhisperModelSpec.models){
  val src=WhisperDownload.source(spec);check(WhisperDownload.allowed(src));check(src.path.contains("/resolve/"));check(spec.sha.matches(Regex("[a-f0-9]{64}")))
  for(host in listOf("us.aws.cdn.hf.co","cas-bridge.xethub.hf.co","cdn-lfs.hf.co"))check(WhisperDownload.redirect(src,"https://$host/model?token=abc").host==host)
  for(url in listOf("http://huggingface.co/file","https://huggingface.co.evil.example/file","https://evil.example/file","https://user@huggingface.co/file","https://huggingface.co:444/file","https://huggingface.co/file#fragment","https://127.0.0.1/file"))check(runCatching{WhisperDownload.redirect(src,url)}.isFailure)
 }
 val literary=listOf(94,73,80,61,57,26,22,13)
 check(WhisperModelSpec.models.map{it.literaryEdits}==literary)
 for((model,edits) in WhisperModelSpec.models.zip(literary)){
   check(model.russianAdvice.contains("$edits/98")&&model.russianAdvice.contains("Синтетическая речь")&&model.russianAdvice.contains("точность пения не гарантирована"))
 }
 check(WhisperModelSpec.models.filter{it.weakRussian}.all{it.russianAdvice.contains("Только черновик")})
 println("PASS: actual eight-model QA153 literary errors, explicit scope and updated Russian draft tier")
 val specs=WhisperModelSpec.models
 val base=WhisperModelSpec.bySize(59707625L)
 val small=WhisperModelSpec.bySize(190085487L)
 val q5Checks=listOf(
  base?.id=="base-q5_1",small?.id=="small-q5_1",
  WhisperModelSpec.matches(59707625L,"422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898"),
  WhisperModelSpec.matches(190085487L,"ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"),
  base?.source?.endsWith("/ggml-base-q5_1.bin")==true,
  small?.source?.endsWith("/ggml-small-q5_1.bin")==true,
  (base?.minFreeRam?:0)>=768L*1024*1024,
  (small?.minFreeRam?:0)>=1536L*1024*1024,
  specs.map{it.id}.toSet().containsAll(listOf("tiny","base","small")),
  specs.map{it.size}.distinct().size==specs.size,
  !WhisperModelSpec.matches(59707625L,"0".repeat(64)),
  !WhisperModelSpec.matches(190085488L,"ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"),
  WhisperModelSpec.maxBytes==1081140203L,
  WhisperModelSpec.bySize(539212467L)?.id=="medium-q5_0",
  WhisperModelSpec.bySize(574041195L)?.id=="large-v3-turbo-q5_0",
  WhisperModelSpec.bySize(1081140203L)?.id=="large-v3-q5_0")
 q5Checks.forEachIndexed{i,pass->check(pass){"Q5 catalogue case ${i+1}"}}
 println("PASS: 16 compact and extended multilingual Whisper catalogue checks")
 val ast=ModelCatalog.entries.single{it.kind==ModelCatalog.Kind.GENRE}
 check(ast.id=="ast-gtzan-fp32"&&ast.sizeMb==345&&ast.sha256=="71bbd4bd350fdee6c6940778a5a9c85471628cec91a505bad1d4f5cd6b3fb673")
 println("PASS: memory threshold boundaries, pinned full precision AST metadata, official Whisper redirect and unsafe host rejection")
}
