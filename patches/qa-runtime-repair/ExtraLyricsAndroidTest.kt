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
    @Test fun triesAlternativeOnceAfterEmptyResult(){
        val calls=mutableListOf<String>()
        val forms=listOf("Tatu" to "Nas ne dogonyat","Тату" to "Нас не догонят")
        val result=ExtraLyrics.lookupFirst(forms){url->
            calls.add(url.toString())
            if(calls.size==1)null else """{"lyrics":"Тестовые слова"}"""
        }
        assertEquals("Тестовые слова",result)
        assertEquals(2,calls.size)
        assertTrue(calls[1].contains("%D0%9D"))
    }

    @Test fun mixedScriptFallbackKeepsTheUnchangedField(){
        val latinTitle=LyricsMatch.alternateProviderQuery(LyricsMatch.Query("All About Us","Тату"))!!
        assertEquals("All About Us",latinTitle.title)
        assertEquals("t.A.T.u.",latinTitle.artist)
        val latinArtist=LyricsMatch.alternateProviderQuery(LyricsMatch.Query("Нас не догонят","t.A.T.u."))!!
        assertEquals("t.A.T.u.",latinArtist.artist)
        assertEquals("nas ne dogonyat",latinArtist.title)
    }

}
