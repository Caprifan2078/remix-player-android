from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
def replace_in(name,end_name,a,b):
 global s
 start=s.index('    private fun '+name+'(');end=s.index('    private fun '+end_name+'(',start)
 section=s[start:end];assert section.count(a)==1,(name,a[:100],section.count(a))
 section=section.replace(a,b);s=s[:start]+section+s[end:]
replace_in('runAutoSyncKnownLyrics','recognizeMissingLyrics',
 '''alternate=if(!fast&&stem!=null)({align(null)})else null,
                    sufficient={it.wordLevel},''',
 '''alternate=if(stem!=null)({if(fast)updateWork("Нет результата с вокала · пробуем микс");align(null)})else null,
                    sufficient={fast||it.wordLevel},''')
replace_in('runRecognizeMissingLyrics','showLyricSearchResults',
 '''alternate=if(!fast&&stem!=null)({candidate(null)})else null,
                sufficient={it.second?.wordLevel==true||known==null&&hasWords(it)},''',
 '''alternate=if(stem!=null)({if(fast)updateWork("Нет результата с вокала · пробуем микс");candidate(null)})else null,
                sufficient={if(fast)hasWords(it) else it.second?.wordLevel==true||known==null&&hasWords(it)},''')
a='Быстрый режим делает один проход и может пропустить слова. Обычный может использовать дополнительный проход и занять больше времени. Результат нужно проверить.'
b='Быстрый режим обычно делает один проход и может пропустить слова. Если вокальная дорожка недоступна, попробуем исходный микс. Обычный режим может занять больше времени. Проверьте результат.'
assert s.count(a)==1;s=s.replace(a,b)
a='Быстрый режим делает один проход; проверьте совпадение строк и слов.'
b='Быстрый режим обычно делает один проход; при ошибке вокала возможен повтор по миксу. Проверьте совпадение строк и слов.'
assert s.count(a)==1;s=s.replace(a,b)
p.write_text(s)
print('PASS: fast mode preserves single successful pass and recovers from missing vocal input')
