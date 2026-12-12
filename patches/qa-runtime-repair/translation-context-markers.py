from pathlib import Path
import sys

p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/LyricTranslation.kt'
s=p.read_text()
def change(old,new):
    global s
    assert s.count(old)==1, (old[:100],s.count(old))
    s=s.replace(old,new)
change('''            }){ done->status("Перевод текста · $done/${lines.size} строк · ${done*100/lines.size}%") }''',
       '''            },contextualMarkers=true){ done->status("Перевод текста · $done/${lines.size} строк · ${done*100/lines.size}%") }''')
change('''    fun translate(lines: List<String>, request: (String) -> String, progress: (Int) -> Unit = {}): List<String> {''',
'''    /** Only use marked context when every boundary survives in order, exactly once. */
    private fun marked(block:List<String>, request:(String)->String):List<String>? {
        if(block.size<2||block.any{it.contains("⟦RP")})return null
        val markers=(0..block.size).map{"⟦RP${it}⟧"}
        val input=block.indices.joinToString(" "){markers[it]+block[it]}+markers.last()
        if(input.length>MAX_CHARS)return null
        val result=try{request(input)}catch(e:Exception){
            if(e is InterruptedException||Thread.currentThread().isInterrupted)throw e
            return null
        }
        cancelled()
        val matches=Regex("⟦RP[0-9]+⟧").findAll(result).toList()
        if(matches.map{it.value}!=markers||result.substring(0,matches.first().range.first).isNotBlank()||result.substring(matches.last().range.last+1).isNotBlank())return null
        val rows=(0 until block.size).map{i->result.substring(matches[i].range.last+1,matches[i+1].range.first).trim().replace(Regex("\\\\s+")," ")}
        return rows.takeIf{it.all{line->line.isNotBlank()&&!line.contains("⟦RP")}}
    }
    fun translate(lines: List<String>, request: (String) -> String, progress: (Int) -> Unit = {}): List<String> =
        translate(lines,request,false,progress)
    fun translate(lines: List<String>, request: (String) -> String, contextualMarkers:Boolean, progress: (Int) -> Unit = {}): List<String> {''')
change('''        val out = ArrayList<String>(lines.size)
        var i = 0''', '''        val out = ArrayList<String>(lines.size)
        // Probe paired context at most once after a failed block/marker translation.
        // If a translator collapses pairs too, fall back without repeated probes.
        var pairContextAvailable=true
        var i = 0''')
change('''            } else {
                for (line in block) {
                    cancelled()''',
r'''            } else {
                val contextual=if(contextualMarkers)marked(block,::translateBlock)else null
                if(contextual!=null){out.addAll(contextual)}else if(contextualMarkers&&pairContextAvailable&&block.size>=3){
                    var at=0
                    while(at<block.size){
                        cancelled()
                        if(pairContextAvailable&&at+1<block.size){
                            val pair=try{
                                translateBlock(block[at]+"\n"+block[at+1]).replace("\r\n","\n").replace('\r','\n').trim().split('\n').map{it.trim()}
                            }catch(e:Exception){
                                if(e is InterruptedException||Thread.currentThread().isInterrupted)throw e
                                null
                            }
                            if(pair!=null&&pair.size==2&&pair.all{it.isNotBlank()}){out.addAll(pair);at+=2;continue}
                            pairContextAvailable=false
                        }
                        val single=translateBlock(block[at]).trim().replace(Regex("\\s+")," ")
                        cancelled();require(single.isNotBlank()){ "Пустая строка перевода" }
                        out.add(single);at++
                    }
                }else for (line in block) {
                    cancelled()''')
p.write_text(s)
print('PASS: attempt context-preserving line recovery before single-line fallback')
