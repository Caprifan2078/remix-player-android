#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:100],s.count(a));p.write_text(s.replace(a,b))
p=src/'LyricBlockTiming.kt'
edit(p,'    fun scale(a:LyricRetiming.Anchor', '''    /** Fine correction only for an already measured anchor; never invent a mark. */
    fun nudge(mark:Long?,step:Long,duration:Long):Long? {
        if(mark==null||duration !in 1..LIMIT||mark !in 0..duration||step !in -1000L..1000L)return null
        return (mark+step).coerceIn(0,duration)
    }
    fun scale(a:LyricRetiming.Anchor''')
p=src/'MainActivity.kt'
edit(p,'''        val pickButtons=ArrayList<Button>();val markButtons=ArrayList<Button>()
        val summary=label("",14,accent);val preview=label("",13,muted)''','''        val pickButtons=ArrayList<Button>();val markButtons=ArrayList<Button>()
        var selectedMark=0;var adjustedBlock:String?=null
        var selectMark:Button?=null;var earlier:Button?=null;var later:Button?=null
        val summary=label("",14,accent);val preview=label("",13,muted)''')
edit(p,'''            preview.text=if(block){
                val count=(indices[1]-indices[0]+1).coerceAtLeast(0)
                "Блок: "+count+" строк. "+(if(factor!=null)"Слова и строки блока изменятся; соседние метки останутся прежними." else "Отметьте оба начала.")
            }else if(factor==null)"" else "Будут скорректированы все метки слов и строк. При выходе за границы файла исходный текст сохранится."
            finish.isEnabled=factor!=null''','''            adjustedBlock=if(block&&pair!=null&&factor!=null)LyricBlockTiming.apply(before,pair.first,pair.second,duration)else null
            selectMark?.text=if(selectedMark==0)"Правка: первая" else "Правка: последняя"
            val canNudge=marks[selectedMark]!=null
            earlier?.isEnabled=canNudge;later?.isEnabled=canNudge
            preview.text=if(block){
                val count=(indices[1]-indices[0]+1).coerceAtLeast(0)
                val detail=when{
                    pair==null->"Отметьте оба начала."
                    adjustedBlock==null->"Метки конфликтуют с соседними строками или выходят за допустимые границы. Уточните отметки."
                    else->LyricSync.stamp(pair.first.measuredMs)+" → "+LyricSync.stamp(pair.second.measuredMs)+". Соседние строки сохранятся."
                }
                "Блок: "+count+" строк. "+detail
            }else if(factor==null)"" else "Будут скорректированы все метки слов и строк. При выходе за границы файла исходный текст сохранится."
            finish.isEnabled=if(block)adjustedBlock!=null else factor!=null''')
edit(p,'''indices[i]=j;marks[i]=null;refresh()''','''indices[i]=j;marks[i]=null;selectedMark=i;refresh()''')
edit(p,'''marks[i]=player.currentPosition.coerceIn(0,duration);refresh()''','''marks[i]=player.currentPosition.coerceIn(0,duration);selectedMark=i;refresh()''')
edit(p,'''            markButtons.add(mark);panel.addView(mark)
        }
        val seek=SeekBar(this).apply{''','''            markButtons.add(mark);panel.addView(mark)
        }
        if(block){
            fun nudge(step:Long){guarded{LyricBlockTiming.nudge(marks[selectedMark],step,duration)?.let{marks[selectedMark]=it;refresh()}}}
            val fine=row()
            earlier=btn("−100 мс"){nudge(-100)}
            selectMark=btn("Правка: первая"){guarded{selectedMark=1-selectedMark;refresh()}}
            later=btn("+100 мс"){nudge(100)}
            fine.addView(earlier,weight());fine.addView(selectMark,LinearLayout.LayoutParams(0,-2,1.8f));fine.addView(later,weight());panel.addView(fine)
        }
        val seek=SeekBar(this).apply{''')
edit(p,'''            val adjusted=if(block)LyricBlockTiming.apply(before,pair.first,pair.second,duration) else LyricRetiming.apply(before,pair.first,pair.second,duration)''','''            val adjusted=if(block)adjustedBlock else LyricRetiming.apply(before,pair.first,pair.second,duration)''')
print('PASS: measured-marker fine adjustment, actual transform preview and collision guard before save')
