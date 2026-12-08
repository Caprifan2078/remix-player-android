"""Bound cancelled web-search work and keep browser fallback available during a request."""
from pathlib import Path
import shutil,sys
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
shutil.copyfile(Path(__file__).with_name('FragmentRequestQueue.kt'),src/'FragmentRequestQueue.kt')
p=src/'MainActivity.kt';s=p.read_text();start=s.index('    private fun fragmentSearch(');end=s.index('    private fun editSavedTranslation(',start);part=s[start:end]
def replace(old,new):
    global part
    assert part.count(old)==1,(old[:90],part.count(old));part=part.replace(old,new)
replace('''        val worker=Executors.newSingleThreadExecutor()
        var job:java.util.concurrent.Future<*>?=null''','''        val worker=FragmentRequestQueue()''')
replace('generation++;job?.cancel(true);results.removeAllViews()','generation++;worker.cancel();results.removeAllViews()')
replace('''        fun search(){
            val input=phrase.text.toString()''','''        fun search(){
            if(!dialog.isShowing)return
            val input=phrase.text.toString()''')
replace('''            job?.cancel(true);results.removeAllViews()''','''            worker.cancel();results.removeAllViews()''')
replace('''            job=worker.submit {
                val response''','''            results.addView(btn("Открыть этот запрос в браузере"){openSearchPage(url)})
            results.addView(btn("Искать эту фразу в Яндексе"){openSearchPage(FragmentSearch.url(input,yandex=true))})
            worker.replace {
                val response''')
replace('''                    val hits=response.getOrNull().orEmpty()''','''                    results.removeAllViews()
                    val hits=response.getOrNull().orEmpty()''')
replace('generation++;job?.cancel(true);worker.shutdownNow();recognitionTicket?.let{workGate.cancel(it)}','generation++;worker.close();recognitionTicket?.let{workGate.cancel(it)}')
p.write_text(s[:start]+part+s[end:])
