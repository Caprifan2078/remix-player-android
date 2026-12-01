package app.remix.player

import java.net.URLEncoder
import java.util.Locale

/** Search official storefronts and artist pages. Never transfer download permissions. */
internal object MusicPortal {
    data class Source(val name:String,val description:String,val url:String)
    fun sources(title:String,artist:String,edition:String="",year:String=""):List<Source>{
        val q=listOf(artist,title,edition,year).map{it.trim()}.filter{it.isNotBlank()}.distinct().joinToString(" ").take(300)
        val enc=URLEncoder.encode(q,"UTF-8")
        return listOf(
            Source("Bandcamp","Прослушивание и покупка / бесплатные релизы автора",if(q.isEmpty())"https://bandcamp.com/" else "https://bandcamp.com/search?q="+enc),
            Source("SoundCloud","Ремиксы и независимые исполнители; файл, если автор разрешил",if(q.isEmpty())"https://soundcloud.com/discover" else "https://soundcloud.com/search/sounds?q="+enc),
            Source("Beatport","Магазин электронных релизов и DJ-версий",if(q.isEmpty())"https://www.beatport.com/" else "https://www.beatport.com/search?q="+enc),
            Source("Jamendo","Независимые релизы и разрешённые загрузки","https://www.jamendo.com/"),
            Source("Audius","Стриминг и загрузки по разрешению автора","https://audius.co/")
        )
    }
    fun year(date:String):String=Regex("^(?:19|20)\\d{2}(?=-|$)").find(date.trim())?.value.orEmpty()
    fun version(title:String,edition:String):String{
        val value=edition.trim()
        if(value.isNotEmpty())return value.take(100)
        val t=title.lowercase(Locale.ROOT)
        return when{
            Regex("\\b(?:demo|демо)\\b").containsMatchIn(t)->"Демоверсия"
            Regex("\\b(?:nightcore)\\b").containsMatchIn(t)->"Nightcore"
            Regex("\\b(?:sped[ -]?up|speed[ -]?up)\\b|ускоренн").containsMatchIn(t)->"Ускоренная версия"
            Regex("\\bslowed\\b|замедленн").containsMatchIn(t)->"Замедленная версия"
            Regex("\\b(?:remix|rework)\\b|ремикс").containsMatchIn(t)->"Ремикс"
            Regex("\\b(?:live|concert)\\b|концерт").containsMatchIn(t)->"Концертная запись"
            Regex("\\b(?:remaster(?:ed)?)\\b|ремастер").containsMatchIn(t)->"Ремастер"
            Regex("\\b(?:extended|club mix)\\b").containsMatchIn(t)->"Расширенная / клубная версия"
            Regex("\\b(?:radio edit|radio mix)\\b").containsMatchIn(t)->"Радиоверсия"
            Regex("\\b(?:acoustic)\\b|акустич").containsMatchIn(t)->"Акустическая версия"
            Regex("\\b(?:instrumental)\\b|инструментал").containsMatchIn(t)->"Инструментальная версия"
            else->"Версия не указана"
        }
    }
    fun detail(title:String,edition:String,date:String):String=(year(date).ifBlank{"Год неизвестен"})+" · "+version(title,edition)
}
