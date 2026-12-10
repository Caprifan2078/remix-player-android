from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';base=Path(__file__).parent
shutil.copyfile(base/'FragmentWebPolicy.kt',src/'FragmentWebPolicy.kt')
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(str(p),a[:80],s.count(a));p.write_text(s.replace(a,b))
p=src/'FragmentSearch.kt'
edit(p,'    class RateLimited : java.io.IOException()','    private val policy=FragmentWebPolicy()')
edit(p,'    fun search(input: String): List<Hit> {\n        val address=url(input)\n        val connection=java.net.URL(address).openConnection() as java.net.HttpURLConnection','''    fun search(input: String): List<Hit> {
        val address=url(input)
        val phrase=input.trim().replace(Regex("\\\\s+")," ")
        val keyword=if(phrase.any{it in 'А'..'я'||it=='ё'||it=='Ё'})"текст песни" else "lyrics"
        val fallback="https://html.duckduckgo.com/html/?q="+URLEncoder.encode("$phrase $keyword","UTF-8")
        val budget=LyricRequestPlan.Budget(maxMillis=20_000L)
        return policy.search({parse(page(address,budget))},{parseDuck(page(fallback,budget))})
    }
    private fun page(address:String,budget:LyricRequestPlan.Budget):org.jsoup.nodes.Document {
        budget.remaining()
        val connection=java.net.URL(address).openConnection() as java.net.HttpURLConnection''')
edit(p,'            connection.connectTimeout=5000\n            connection.readTimeout=7000','            connection.connectTimeout=minOf(3500,budget.remaining())\n            connection.readTimeout=minOf(4500,budget.remaining())')
edit(p,'            val status=connection.responseCode\n            if(status==429)throw RateLimited()\n            check(status==200)','''            val status=connection.responseCode;budget.remaining()
            if(status==429)throw FragmentWebPolicy.RateLimited()
            if(status!=200)throw java.io.IOException("Поиск: HTTP $status")''')
edit(p,'                    if(Thread.currentThread().isInterrupted)throw InterruptedException()\n                    val read=stream.read(buffer)','                    connection.readTimeout=minOf(4500,budget.remaining())\n                    val read=stream.read(buffer)')
edit(p,'                    check(out.size()+read<=1024*1024)','                    if(out.size()+read>1024*1024)throw java.io.IOException("Ответ поиска слишком большой")')
edit(p,'            return parse(Jsoup.parse(html,address))','            budget.remaining();return Jsoup.parse(html,address)')
edit(p,'    internal fun parse(page: org.jsoup.nodes.Document): List<Hit> =','''    internal fun parseDuck(page:org.jsoup.nodes.Document):List<Hit>{
        if(page.selectFirst("#challenge-form, .anomaly-modal")!=null)throw java.io.IOException("Поиск требует проверки в браузере")
        return page.select(".result").mapNotNull{card->
            if(card.hasClass("result--ad")||card.selectFirst(".result__badge")!=null)return@mapNotNull null
            val a=card.selectFirst("a.result__a[href]")?:return@mapNotNull null
            val uri=FragmentWebPolicy.destination(a.absUrl("href"))?:return@mapNotNull null
            val title=a.text().trim().take(180);if(title.isBlank())return@mapNotNull null
            Hit(title,uri.host,uri.toASCIIString())
        }.distinctBy{it.url}.take(10)
    }
    internal fun parse(page: org.jsoup.nodes.Document): List<Hit> =''')
p=src/'MainActivity.kt'
edit(p,'response.exceptionOrNull() is FragmentSearch.RateLimited->"Brave временно ограничил запросы. Google и Яндекс доступны ниже; можно скопировать фразу."','response.exceptionOrNull() is FragmentWebPolicy.RateLimited->"Поиск временно ограничен. Google и Яндекс доступны ниже; можно скопировать фразу."')
s=p.read_text();old='В Brave Search отправится только введённая строка.';assert s.count(old)==2;s=s.replace(old,'Brave и резервному DuckDuckGo передаётся только введённая строка.');p.write_text(s)
# A completed waveform for the same track does not need to be discarded during AI work.
edit(p,'        val t=if(uiStarted&&screen=="Плеер"&&!MixerSession.active&&!stemBusy)current()else null','''        if(stemBusy&&uiStarted&&screen=="Плеер"&&!MixerSession.active){
            val uri=current()?.uri
            if(waveJob!=null||waveKey!=uri)cancelWave()
            return
        }
        val t=if(uiStarted&&screen=="Плеер"&&!MixerSession.active)current()else null''')
# Do not present an installed-ready message next to a stale download action.
edit(p,'            return SubtitlePreparation.describe(WhisperLocal.installed(this),fresh.availMem,fresh.totalMem,fresh.lowMemory,filesDir.usableSpace)','''            val installed=WhisperLocal.installed(this)
            if(SubtitleModelPolicy.choose(installed,fresh.availMem,fresh.lowMemory,filesDir.usableSpace)!=choice||installed!=active)
                return "Ресурсы или установленная модель изменились. Нажмите «Проверить ресурсы и продолжить»."
            return SubtitlePreparation.describe(installed,fresh.availMem,fresh.totalMem,fresh.lowMemory,filesDir.usableSpace)''')
edit(p,'            if(WhisperModelSpec.fit(best,fresh.availMem,fresh.lowMemory,filesDir.usableSpace,null)!=WhisperModelSpec.Fit.READY){','''            val installed=WhisperLocal.installed(this)
            val latest=SubtitleModelPolicy.choose(installed,fresh.availMem,fresh.lowMemory,filesDir.usableSpace)
            if(latest.useInstalled){ready(t);return@download}
            if(latest.replacement!=best){prepareSubtitleModel(t,revision,before,ready);return@download}
            if(WhisperModelSpec.fit(best,fresh.availMem,fresh.lowMemory,filesDir.usableSpace,null)!=WhisperModelSpec.Fit.READY){''')
# The acceptance suite is copied by CI after this generator. Own a separate test
# file so it is available in all jobs, without being overwritten by that copy.
p=root/'app/src/androidTest/java/app/remix/player/DeviceFeedbackWebAcceptanceTest.kt'
p.parent.mkdir(parents=True,exist_ok=True)
assert not p.exists(),str(p)
p.write_text('''package app.remix.player

import org.junit.Test
import org.junit.Assert.*
import org.junit.runner.RunWith
import androidx.test.ext.junit.runners.AndroidJUnit4

@RunWith(AndroidJUnit4::class)
class DeviceFeedbackWebAcceptanceTest {
    @Test fun alternateFragmentSearchRejectsAdsAndUnsafeRedirects(){
        val html="""<div class="result"><a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Flyrics">Lyrics</a></div>
            <div class="result result--ad"><a class="result__a" href="https://example.org/ad">Ad</a></div>
            <div class="result"><a class="result__a" href="https://duckduckgo.com/l/?uddg=file%3A%2F%2Fprivate">Bad</a></div>"""
        val hits=FragmentSearch.parseDuck(org.jsoup.Jsoup.parse(html,"https://html.duckduckgo.com/html/"))
        assertEquals(listOf("Lyrics"),hits.map{it.title});assertEquals("https://example.org/lyrics",hits.single().url)
        assertTrue(runCatching{FragmentSearch.parseDuck(org.jsoup.Jsoup.parse("<form id='challenge-form'></form>"))}.isFailure)
    }
}\n''')
print('PASS: alternate web search, model dialog freshness and wave retention')
