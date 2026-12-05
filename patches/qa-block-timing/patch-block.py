#!/usr/bin/env python3
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';base=Path(__file__).parent
shutil.copyfile(base/'LyricBlockTiming.kt',src/'LyricBlockTiming.kt')
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:100],s.count(a));p.write_text(s.replace(a,b))
p=src/'MainActivity.kt'
edit(p,'                    actions.add(3,"Исправить скорость текста по двум строкам" to {lyricSpeedEditor(track)})','                    actions.add(3,"Исправить скорость всего текста" to {lyricSpeedEditor(track)})\n                    actions.add(3,"Исправить отдельный блок строк" to {lyricSpeedEditor(track,true)})')
edit(p,'private fun lyricSpeedEditor(t:Track){','private fun lyricSpeedEditor(t:Track,block:Boolean=false){')
edit(p,'header.addView(label("Исправление скорости текста",20,Color.WHITE,true),weight())','header.addView(label(if(block)"Тайминги блока" else "Исправление скорости текста",20,Color.WHITE,true),weight())')
edit(p,'''        panel.addView(label("Для той же песни без вырезанных куплетов. Выберите две строки, желательно ближе к началу и концу. Во время воспроизведения отметьте реальное начало каждой.",14,muted))
        val indices=intArrayOf(0,cues.lastIndex);val marks=arrayOfNulls<Long>(2)''','''        panel.addView(label(if(block)"Выберите первую и последнюю строки участка. Под музыку отметьте фактическое начало каждой. Меняются только метки выбранного блока; остальная песня сохраняется." else "Для той же песни без вырезанных куплетов. Выберите две строки, желательно ближе к началу и концу. Во время воспроизведения отметьте реальное начало каждой.",14,muted))
        val start=if(block)Lrc.current(cues,player.currentPosition).coerceIn(0,cues.lastIndex-1) else 0
        val indices=intArrayOf(start,if(block)minOf(start+3,cues.lastIndex) else cues.lastIndex);val marks=arrayOfNulls<Long>(2)''')
edit(p,'            val pair=anchors();val factor=pair?.let{LyricRetiming.scale(it.first,it.second,duration)}','            val pair=anchors();val factor=pair?.let{if(block)LyricBlockTiming.scale(it.first,it.second,duration) else LyricRetiming.scale(it.first,it.second,duration)}')
edit(p,'''            summary.text=when{pair==null->"Отмечено "+marks.count{it!=null}+" из 2";factor==null->"Нужны две последовательные строки с разницей не менее 5 секунд";else->"Скорость меток: "+String.format(java.util.Locale.US,"%.3f",1.0/factor)+"×"}
            preview.text=if(factor==null)"" else "Будут скорректированы все метки слов и строк. При выходе за границы файла исходный текст сохранится."''','''            summary.text=when{pair==null->"Отмечено "+marks.count{it!=null}+" из 2";factor==null->if(block)"Нужны две разные последовательные строки и корректные отметки" else "Нужны две последовательные строки с разницей не менее 5 секунд";else->"Скорость меток: "+String.format(java.util.Locale.US,"%.3f",1.0/factor)+"×"}
            preview.text=if(block){
                val count=(indices[1]-indices[0]+1).coerceAtLeast(0)
                "Блок: "+count+" строк. "+(if(factor!=null)"Слова и строки блока изменятся; соседние метки останутся прежними." else "Отметьте оба начала.")
            }else if(factor==null)"" else "Будут скорректированы все метки слов и строк. При выходе за границы файла исходный текст сохранится."''')
edit(p,'            val adjusted=LyricRetiming.apply(before,pair.first,pair.second,duration)','            val adjusted=if(block)LyricBlockTiming.apply(before,pair.first,pair.second,duration) else LyricRetiming.apply(before,pair.first,pair.second,duration)')
edit(p,'        finish=btn("Применить поправку"){guarded{','        finish=btn(if(block)"Сохранить блок" else "Применить поправку"){guarded{')
p=src/'MusicPortal.kt'
edit(p,'''            Source("Audius","Стриминг и загрузки по разрешению автора","https://audius.co/")''','''            Source("Audius","Стриминг и загрузки по разрешению автора","https://audius.co/"),
            Source("Free Music Archive","Музыка независимых авторов; условия лицензии у трека",if(q.isEmpty())"https://freemusicarchive.org/" else "https://freemusicarchive.org/search/?quicksearch="+enc),
            Source("ccMixter","Авторские ремиксы, вокал и инструменталы; лицензия у записи",if(q.isEmpty())"https://dig.ccmixter.org/" else "https://dig.ccmixter.org/search?searchp="+enc),
            Source("Newgrounds Audio","Электроника и независимые авторы; загрузка если доступна","https://www.newgrounds.com/audio/browse"),
            Source("Musopen","Классическая музыка; проверяйте условия записи и лимиты","https://musopen.org/music/")''')
print('PASS: independent block editor, original whole-track correction retained, expanded official portals')
