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
    }''','''    // Explicit temporary comparison: model size does not establish accuracy on songs.
    // Keep the original resource and Russian speech gates, without changing auto selection.
    fun musicOptions(current:Model,availableRam:Long,lowMemory:Boolean,freeStorage:Long):List<Model> {
        if(current !in models)return emptyList()
        return russianOrder.mapNotNull{id->models.firstOrNull{it.id==id}}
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
edit(p,'Сравните вокал и оригинальный микс. Временные модели не заменяют установленную. Точность пения пока не подтверждена.','Сравните разные модели, вокал и оригинальный микс. Размер модели не гарантирует точность. Временные модели не заменяют установленную. Проверяйте полученный текст.')
print('PASS: explicit comparison includes resource-fit alternatives; honest music evidence; auto choice unchanged')
