package app.remix.player

import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.IOException

@RunWith(AndroidJUnit4::class)
class ExtraLyricsAndroidTest {
    @Test fun parserPreservesUnicodeAndRejectsTimedOrMalformed(){
        fun parse(body:String)=ExtraLyrics.lookup("Тату","Нас не догонят"){body}
        assertEquals("Привет\nмир",parse("""{"lyrics":"Привет\nмир"}"""))
        assertNull(parse("""{"lyrics":null}"""))
        assertNull(parse("""{"lyrics":"[00:01]unsafe timing"}"""))
        assertNull(parse("""{"lyrics":""}"""))
        try{parse("not-json");fail("Malformed JSON accepted")}catch(_:IOException){}
    }
}
