package androidx.media3.common
object C {const val ENCODING_PCM_16BIT=2;const val ENCODING_PCM_24BIT=21;const val ENCODING_PCM_32BIT=22;const val ENCODING_PCM_FLOAT=4}
object MimeTypes {const val AUDIO_RAW="audio/raw"}
class Metadata(vararg val entries:Entry){interface Entry;fun length()=entries.size;fun get(i:Int)=entries[i]}
class Format(val sampleMimeType:String?,val pcmEncoding:Int,val channelCount:Int,val metadata:Metadata?)
