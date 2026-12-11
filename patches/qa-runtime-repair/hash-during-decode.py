from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b):
 s=p.read_text();assert s.count(a)==1,(p,a[:100],s.count(a));p.write_text(s.replace(a,b))
p=src/'StemEngine.kt'
old='''    fun decode(context:Context,uri:Uri,raw:File,observe:((Short,Short)->Unit)?=null):Long {
        val ext=MediaExtractor();var codec:MediaCodec?=null'''
new='''    fun decode(context:Context,uri:Uri,raw:File,observe:((Short,Short)->Unit)?=null):Long =
        decodeInternal(context,uri,raw,observe,null)
    /** Hash the exact buffered PCM bytes while writing this private temporary file. */
    internal fun decodeHashed(context:Context,uri:Uri,raw:File):Pair<Long,String> {
        val digest=java.security.MessageDigest.getInstance("SHA-256")
        val frames=decodeInternal(context,uri,raw,null,digest)
        check(!Thread.currentThread().isInterrupted){"Отменено"}
        require(raw.length()==frames*4L){"Неполный PCM"}
        val sha=digest.digest().joinToString(""){"%02x".format(java.util.Locale.ROOT,it)}
        return frames to sha
    }
    private fun decodeInternal(context:Context,uri:Uri,raw:File,observe:((Short,Short)->Unit)?,digest:java.security.MessageDigest?):Long {
        val ext=MediaExtractor();var codec:MediaCodec?=null'''
edit(p,old,new)
edit(p,'            return raw.outputStream().buffered(65536).use{out->','''            val fileOut=raw.outputStream()
            val written=if(digest==null)fileOut else java.security.DigestOutputStream(fileOut,digest)
            return written.buffered(65536).use{out->''')
p=src/'WhisperLocal.kt'
edit(p,'try{var direct=false;if(tmp!=null){status("Декодирование…");','try{var decodedSha:String?=null;var direct=false;if(tmp!=null){status("Декодирование…");')
edit(p,'if(direct)status("Whisper · PCM 16 кГц") else StemEngine.decode(c,uri,tmp)','''if(direct)status("Whisper · PCM 16 кГц") else if(profile==null&&weights==model(c))decodedSha=StemEngine.decodeHashed(c,uri,tmp).second else StemEngine.decode(c,uri,tmp)''')
edit(p,'TranscriptReuse.fingerprint(source)?.let{TranscriptReuse.Key(it,spec.sha,language,beam,stem!=null)}','''(if(tmp!=null&&!direct)decodedSha else TranscriptReuse.fingerprint(source))?.let{TranscriptReuse.Key(it,spec.sha,language,beam,stem!=null)}''')
tests=root/'app/src/androidTest/java/app/remix/player';tests.mkdir(parents=True,exist_ok=True)
shutil.copyfile(Path(__file__).with_name('WhisperDecodeDigestTest.kt'),tests/'WhisperDecodeDigestTest.kt')
print('PASS: hash private decoded PCM while writing; preserve other decoders and stem cache verification')
