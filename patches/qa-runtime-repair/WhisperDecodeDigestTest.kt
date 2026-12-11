package app.remix.player

import androidx.core.content.FileProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class WhisperDecodeDigestTest {
    @Test fun decodedFingerprintMatchesIndependentRead(){
        val c=InstrumentationRegistry.getInstrumentation().targetContext
        val id=java.util.UUID.randomUUID().toString()
        val wav=File(File(c.filesDir,"mixes").apply{mkdirs()},"hash-$id.wav")
        val a=File(c.cacheDir,"hash-$id.pcm");val b=File(c.cacheDir,"hash-$id-check.pcm")
        try{
            val frames=44100L*2
            wav.outputStream().buffered().use{out->
                StemCore.header(out,frames)
                repeat(frames.toInt()){i->val sample=((i*43)%6000-3000).toShort();StemCore.writeShort(out,sample);StemCore.writeShort(out,(-sample.toInt()).toShort())}
            }
            val uri=FileProvider.getUriForFile(c,"app.remix.player.files",wav)
            val (written,sha)=StemEngine.decodeHashed(c,uri,a)
            val normal=StemEngine.decode(c,uri,b)
            assertEquals(normal,written)
            assertEquals(normal*4L,a.length())
            assertEquals(TranscriptReuse.fingerprint(a),sha)
            assertEquals(TranscriptReuse.fingerprint(b),sha)
            assertArrayEquals(b.readBytes(),a.readBytes())
        }finally{wav.delete();a.delete();b.delete()}
    }
}
