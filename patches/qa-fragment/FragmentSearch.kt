package app.remix.player

import java.net.URI
import java.net.URLEncoder
import org.jsoup.Jsoup

internal object FragmentSearch {
    data class Hit(val title: String, val site: String, val url: String)
    private const val endpoint = "https://search.brave.com/search?q="

    class RateLimited : java.io.IOException()

    fun url(input: String, yandex: Boolean = false): String {
        val phrase = input.trim().replace(Regex("\\s+"), " ")
        require(phrase.length in 3..200 && phrase.any(Char::isLetter))
        val keyword = if (phrase.any { it in 'А'..'я' || it == 'ё' || it == 'Ё' }) "текст песни" else "lyrics"
        val base=if(yandex)"https://yandex.ru/search/?text=" else endpoint
        return base + URLEncoder.encode("$phrase $keyword", "UTF-8")
    }

    fun search(input: String): List<Hit> {
        val address=url(input)
        val connection=java.net.URL(address).openConnection() as java.net.HttpURLConnection
        try {
            connection.connectTimeout=5000
            connection.readTimeout=7000
            connection.instanceFollowRedirects=false
            connection.setRequestProperty("Accept","text/html")
            connection.setRequestProperty("User-Agent","RemixPlayer/0.66 (Android; lyrics search)")
            val status=connection.responseCode
            if(status==429)throw RateLimited()
            check(status==200)
            val html=connection.inputStream.buffered().use{stream->
                val buffer=ByteArray(8192)
                val out=java.io.ByteArrayOutputStream()
                while(true){
                    if(Thread.currentThread().isInterrupted)throw InterruptedException()
                    val read=stream.read(buffer)
                    if(read<0)break
                    check(out.size()+read<=1024*1024)
                    out.write(buffer,0,read)
                }
                out.toString("UTF-8")
            }
            return parse(Jsoup.parse(html,address))
        } finally {connection.disconnect()}
    }

    internal fun parse(page: org.jsoup.nodes.Document): List<Hit> =
        page.select("[data-type=web]").mapNotNull { card ->
            val title = card.selectFirst(".search-snippet-title, a .title") ?: return@mapNotNull null
            val link = title.closest("a[href]") ?: return@mapNotNull null
            val uri = runCatching { URI(link.absUrl("href")) }.getOrNull() ?: return@mapNotNull null
            if (uri.scheme != "https" || uri.host.isNullOrBlank() || uri.userInfo != null) return@mapNotNull null
            val name = title.text().trim().take(180)
            if (name.isEmpty()) return@mapNotNull null
            Hit(name, card.selectFirst("cite")?.ownText()?.trim()?.take(80).orEmpty(), uri.toASCIIString())
        }.distinctBy { it.url }.take(10)
}
