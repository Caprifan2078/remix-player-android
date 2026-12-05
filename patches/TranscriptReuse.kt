package app.remix.player

import java.io.File
import java.io.IOException
import java.io.InterruptedIOException
import java.security.MessageDigest
import java.util.Locale

/** Bounded memory-only LRU: at most eight results and 400,000 UTF-16 code units. Reuse requires identical decoded PCM and decode settings. */
internal class TranscriptReuse {
    data class Key(val pcmSha:String,val modelSha:String,val language:String,val beam:Int,val vocals:Boolean)
    private val cache=LinkedHashMap<Key,String>(8,.75f,true)
    private var characters=0
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException()}
    @Synchronized fun get(key:Key):String?{cancelled();return cache[key]}
    @Synchronized fun put(key:Key,raw:String){
        cancelled()
        cache.remove(key)?.let{characters-=it.length}
        if(raw.isBlank()||raw.length>200_000)return
        cache[key]=raw;characters+=raw.length
        while(cache.size>8||characters>400_000){
            val it=cache.entries.iterator();val oldest=it.next()
            characters-=oldest.value.length;it.remove()
        }
    }
    companion object {
        // Cache identity is optional. Failed reads must not abort fresh recognition.
        fun fingerprint(file:File):String? = try {
            fingerprintChecked(file)
        } catch (e:InterruptedIOException) {
            Thread.currentThread().interrupt()
            throw InterruptedException("Audio fingerprint interrupted").apply{initCause(e)}
        } catch (_:IOException) {
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            null
        } catch (_:SecurityException) {
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            null
        }
        private fun fingerprintChecked(file:File):String? {
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            val size=file.length();val modified=file.lastModified()
            if(size !in 1..160_000_000L)return null
            val digest=MessageDigest.getInstance("SHA-256");var total=0L
            file.inputStream().buffered().use{input->
                val b=ByteArray(65536)
                while(true){
                    if(Thread.currentThread().isInterrupted)throw InterruptedException()
                    val n=input.read(b);if(n<0)break;total+=n;if(total>size)return null;digest.update(b,0,n)
                }
            }
            if(Thread.currentThread().isInterrupted)throw InterruptedException()
            if(total!=size||file.length()!=size||file.lastModified()!=modified)return null
            return digest.digest().joinToString(""){ "%02x".format(Locale.ROOT,it) }
        }
        private val russianTag=Regex("""(?iu)(?<![\p{L}\p{N}])(?:na[ _-]+russkom|russian[ _-]+(?:cover|version)|на[ _-]+русском|русская[ _-]+версия|русский[ _-]+кавер)(?![\p{L}\p{N}])|[【\[(]\s*(?:rus|ru|russian|рус|русский)\s*[】\])]""")
        private val englishTag=Regex("""(?iu)(?<![\p{L}\p{N}])(?:english[ _-]+(?:cover|version)|на[ _-]+английском|английская[ _-]+версия|английский[ _-]+кавер)(?![\p{L}\p{N}])|[【\[(]\s*(?:eng|en|english|англ|английский)\s*[】\])]""")
        fun language(title:String,known:List<String>?):String {
            val normalized=java.text.Normalizer.normalize(title,java.text.Normalizer.Form.NFKC)
            val ru=russianTag.containsMatchIn(normalized);val en=englishTag.containsMatchIn(normalized)
            if(ru&&en)return "auto"
            // A catalogue may return the original lyrics for a translated cover.
            // Conflicting language evidence must not force the original language.
            if(!known.isNullOrEmpty())return if(en)"auto" else LyricsMatch.referenceLanguage(known)
            if(en)return "en"
            var letters=0;var cyrillic=0
            for(ch in normalized)if(ch.isLetter()){
                letters++
                if(ch in 'А'..'я'||ch=='Ё'||ch=='ё')cyrillic++
            }
            // One Cyrillic character in an otherwise Latin title is not reliable language evidence.
            // Short, fully Cyrillic titles such as "Я" remain valid Russian hints.
            val russianTitle=letters>0&&(cyrillic==letters||cyrillic>=3&&cyrillic*100L>=letters*60L)
            return if(ru||russianTitle)"ru" else "auto"
        }
    }
}
