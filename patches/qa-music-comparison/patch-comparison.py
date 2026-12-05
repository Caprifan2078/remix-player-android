#!/usr/bin/env python3
"""Allow explicit model comparison without assuming size implies singing accuracy."""
from pathlib import Path
import sys
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:120],s.count(a));p.write_text(s.replace(a,b))
p=src/'WhisperModelSpec.kt'
edit(p,'''    // Candidate order from speech evidence and resource cost, not a singing claim.
    fun musicOptions(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long):List<Model> {
        if(current !in models)return emptyList()
        val order=listOf("large-v3-q5_0","large-v3-turbo-q5_0","medium-q5_0","small","small-q5_1","base","base-q5_1","tiny")
        val rank=order.indexOf(current.id)
        return russianOrder.mapNotNull{id->models.firstOrNull{it.id==id}}
            .filter{!it.weakRussian&&order.indexOf(it.id)<rank&&fit(it,availableRam,lowMemory,freeStorage,null)==Fit.READY}
    }''','''    // QA87 song comparison: measured candidates first by edits on the same corpus;
    // unmeasured candidates follow in previous relative order. No auto selection change.
    private val musicComparisonOrder=listOf("medium-q5_0","small-q5_1","large-v3-turbo-q5_0","large-v3-q5_0","small")
    fun musicOptions(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long):List<Model> {
        if(current !in models)return emptyList()
        return musicComparisonOrder.mapNotNull{id->models.firstOrNull{it.id==id}}
            .filter{!it.weakRussian&&it.id!=current.id&&fit(it,availableRam,lowMemory,freeStorage,null)==Fit.READY}
    }''')
edit(p,'        val description get()=when(id){','''        /** QA87 diagnostic, run 47472043517: four licensed songs, three speeds,
         * 534 reference words per model. Host CLI, not Android or Russian singing. */
        val musicAdvice:String get(){
            val result=when(id){
                "small-q5_1"->"231/534 ошибок (43,3%)"
                "medium-q5_0"->"197/534 ошибок (36,9%)"
                "large-v3-turbo-q5_0"->"241/534 ошибок (45,1%)"
                else->return "Сопоставимого теста пения для этой модели пока нет."
            }
            return "Тест песен QA87: $result. Четыре песни, EN/FR/DE/ES, три скорости; без русского вокала. Результат ограниченной выборки на ПК, не гарантия точности."
        }
        val description get()=when(id){''')
p=src/'MainActivity.kt'
edit(p,'Нет доступной более сильной модели или выделенного вокала','Нет доступной альтернативной модели или выделенного вокала')
edit(p,'''        val actions=options.mapIndexed{index,spec->
            val tag=if(index==0)"Подходит · " else if(spec.id=="small-q5_1")"Меньше загрузка · " else ""''','''        val actions=options.map{spec->
            val tag=if(spec.size<currentModel.size)"Меньше загрузка · " else ""''')
edit(p,'spec.russianAdvice+" (синтетическая речь, не пение).\\n"+reason(state)','spec.russianAdvice+"\\n"+spec.musicAdvice+"\\n"+reason(state)')
edit(p,'(прошла базовый тест речи; пение не проверено)','(прошла базовый тест русской речи; русский вокал не измерен)')
edit(p,'sheet(spec.title,spec.russianAdvice+"\\nВременная загрузка: "','sheet(spec.title,spec.russianAdvice+"\\n"+spec.musicAdvice+"\\nВременная загрузка: "')
edit(p,'Сравните вокал и оригинальный микс. Временные модели не заменяют установленную. Точность пения пока не подтверждена.','Сначала альтернативы с результатами одного теста песен QA87 (EN/FR/DE/ES), по числу ошибок; затем модели без сопоставимого теста. Это порядок сравнения, не прогноз качества русского вокала. Сравните вокал и оригинальный микс. Временные модели не заменяют установленную.')
print('PASS: explicit comparison includes resource-fit alternatives; honest music evidence; auto choice unchanged')



# Both the early narrow and expanded test contracts occur in the overlay chain.
# Keep the assertion and reject unrecognized model membership.
import re
def fix(s):
    rules=[('turbo', [('large-v3-q5_0',),('medium-q5_0','large-v3-q5_0','small','small-q5_1')], ('medium-q5_0','small-q5_1','large-v3-q5_0','small')),('models.last()', [(),('large-v3-turbo-q5_0','medium-q5_0','small','small-q5_1')], ('medium-q5_0','small-q5_1','large-v3-turbo-q5_0','small'))]
    for arg,old,new in rules:
        call=r'WhisperModelSpec\s*\.\s*musicOptions\s*\(\s*'+re.escape(arg)+r'\s*,\s*Long\s*\.\s*MAX_VALUE\s*,\s*false\s*,\s*Long\s*\.\s*MAX_VALUE\s*\)'
        pattern=r'('+call+r')(?:\s*\.\s*map\s*\{\s*it\s*\.\s*id\s*\}\s*==\s*(?:listOf\s*\(\s*((?:"[a-z0-9_\-]+"\s*,?\s*)*)\)|emptyList\s*\(\s*\))|\s*\.\s*isEmpty\s*\(\s*\))'
        def replace(m):
            previous=tuple(re.findall(r'"([a-z0-9_\-]+)"',m.group(2) or ''))
            assert previous in old or previous==new,(arg,previous)
            return m.group(1)+'.map{it.id}==listOf('+','.join('"'+x+'"' for x in new)+')'
        s,count=re.subn(pattern,replace,s)
        assert count==1,(arg,count)
    return s
p=Path(sys.argv[1])/'tests/WhisperModel62Test.kt'
s=p.read_text();p.write_text(fix(s))
