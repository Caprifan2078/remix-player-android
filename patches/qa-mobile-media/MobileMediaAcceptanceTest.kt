package app.remix.player

import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MobileMediaAcceptanceTest {
    @Test fun bundledLanguageDetectionDoesNotNeedTranslationDownload() {
        val samples=listOf(
            "en" to "Today the sun is shining and the children are walking through the quiet garden. We can hear the birds singing in the trees.",
            "ru" to "Сегодня светит солнце, и дети гуляют по тихому саду. Мы слышим, как птицы поют на деревьях.",
            "es" to "Hoy brilla el sol y los niños pasean por el jardín tranquilo. Podemos escuchar a los pájaros cantando en los árboles."
        )
        for((language,phrase) in samples) {
            val result=runCatching { LyricTranslation.translate(listOf(phrase),"auto",language,false) }
            assertEquals(language, "Текст уже на выбранном языке",result.exceptionOrNull()?.message)
        }
    }
}
