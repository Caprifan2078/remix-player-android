#!/usr/bin/env python3
"""Restore list width, reduce player dead space and refresh explicit AI memory preflight."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
def edit(a,b):
    s=p.read_text();assert s.count(a)==1,(a[:120],s.count(a));p.write_text(s.replace(a,b))
edit('''            scrollBarStyle=View.SCROLLBARS_INSIDE_INSET
            // Keep the gutter in the final padding assignment below.''','''            // Overlay the scrollbar at the edge instead of adding a second inset.
            scrollBarStyle=View.SCROLLBARS_INSIDE_OVERLAY''')
edit('setPadding(0,0,dp(32),dp(6));clipToPadding=false','setPadding(0,0,0,dp(6));clipToPadding=false')
edit('''                list.setPadding(0,0,dp(if(fast)64 else 8),dp(6))
                list.isFastScrollAlwaysVisible=fast''','''                // Keep the menu center outside the native fast-scroll touch zone,
                // but reclaim the old 64dp permanent gutter. Thumb is transient.
                list.setPadding(0,0,dp(if(fast)24 else 0),dp(6))''')
edit('''            songs=emptyList();matches=emptyMap();list.isFastScrollAlwaysVisible=false;list.isFastScrollEnabled=false;adapter.notifyDataSetChanged()''','''            songs=emptyList();matches=emptyMap();list.isFastScrollAlwaysVisible=false;list.isFastScrollEnabled=false;list.setPadding(0,0,0,dp(6));adapter.notifyDataSetChanged()''')
edit('divider=null;dividerHeight=dp(6)','divider=null;dividerHeight=dp(4)')
edit('''                    val names=column();val title=label("",16,Color.WHITE,true).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END}
                    val artist=label("",13,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END}
                    val match=label("",12,accent).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END}''','''                    val names=column();val title=label("",16,Color.WHITE,true).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END;setPadding(dp(6),dp(1),dp(6),0)}
                    val artist=label("",13,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END;setPadding(dp(6),dp(2),dp(6),dp(1))}
                    val match=label("",12,accent).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END;setPadding(dp(6),dp(2),dp(6),dp(1))}''')
edit('''val side=dp(minOf(340,resources.configuration.screenWidthDp-48,(resources.configuration.screenHeightDp*.39).toInt()).coerceAtLeast(100));body.addView(image''','''val side=dp(minOf(440,resources.configuration.screenWidthDp-32).coerceAtLeast(100));body.addView(image''')
edit('''        });body.addView(meta)
        body.addView(View(this),LinearLayout.LayoutParams(-1,0,1f))
        val tools=row()''','''        });body.addView(meta)
        val tools=row()''')
edit('''private fun sheet(title:String,subtitle:String="",actions:List<Pair<String,()->Unit>>){''','''private fun sheet(title:String,subtitle:String="",actions:List<Pair<String,()->Unit>>,liveSubtitle:(()->String)?=null){''')
edit('''        if(subtitle.isNotBlank())panel.addView(label(subtitle,13,muted).apply{setLineSpacing(dp(2).toFloat(),1f)})
        val items=column()''','''        val summaryView=if(subtitle.isNotBlank()||liveSubtitle!=null)label(subtitle,13,muted).apply{setLineSpacing(dp(2).toFloat(),1f);panel.addView(this)}else null
        val items=column()''')
edit('''        dialog.show();dialog.window?.apply{setGravity(Gravity.BOTTOM);setLayout(-1,-2);navigationBarColor=surface}
    }
    private fun toast''','''        dialog.show();dialog.window?.apply{setGravity(Gravity.BOTTOM);setLayout(-1,-2);navigationBarColor=surface}
        if(liveSubtitle!=null&&summaryView!=null){
            // Returning from recent apps can free RAM. Refresh the displayed
            // snapshot, never activate a model merely because focus returned.
            val decor=dialog.window?.decorView
            val listener=android.view.ViewTreeObserver.OnWindowFocusChangeListener{focused->
                if(focused&&dialog.isShowing&&!isDestroyed)summaryView.text=liveSubtitle()
            }
            decor?.viewTreeObserver?.addOnWindowFocusChangeListener(listener)
            dialog.setOnDismissListener{decor?.viewTreeObserver?.takeIf{it.isAlive}?.removeOnWindowFocusChangeListener(listener)}
            summaryView.text=liveSubtitle()
        }
    }
    private fun toast''')
edit('''        val best=choice.replacement
        val actions=mutableListOf<Pair<String,()->Unit>>()''','''        val best=choice.replacement
        val actions=mutableListOf<Pair<String,()->Unit>>()
        fun summary():String{
            val fresh=memory()
            return SubtitlePreparation.describe(WhisperLocal.installed(this),fresh.availMem,fresh.totalMem,fresh.lowMemory,filesDir.usableSpace)
        }
        actions.add("Проверить ресурсы и продолжить" to {if(valid())prepareSubtitleModel(t,revision,before,ready)})''')
edit('''        actions.add("Проверить память повторно" to {if(valid())prepareSubtitleModel(t,revision,before,ready)})
        actions.add("Выбрать другую модель" to {whisperModelDialog()})''','''        actions.add("Выбрать другую модель" to {whisperModelDialog()})''')
edit('''        val hint=if(choice.allowDraft)"Установленная "+active?.id+" недостаточно точна на русском. " else if(active!=null)"Установленной модели сейчас не хватает свободной памяти. " else ""
        val message=if(best==null)"Нет подходящей модели с подтверждённым базовым порогом русского. Можно выбрать другой вариант." else "Рекомендуемая модель: "+best.title+". Скачивается один раз, после загрузки обработка продолжится автоматически."
        sheet("Подготовить ИИ для субтитров",hint+message+(best?.let{"\\n"+it.russianAdvice}?:"")+"\\nОЗУ сейчас свободно: "+(mem.availMem/1048576)+" из "+(mem.totalMem/1048576)+" МБ. "+(if(mem.lowMemory)"Android сообщает о нехватке памяти. " else "")+"Свободно на диске: "+(filesDir.usableSpace/1048576)+" МБ.\\nАудио остаётся на устройстве.",actions)''','''        actions.add("Закрыть без распознавания" to {})
        sheet("Распознавание · ресурсы",summary(),actions,liveSubtitle=::summary)''')
# A catalogue hit is useful on its own: make saving the words the first choice.
edit('''            sheet("Найден текст без таймингов","Можно сохранить слова и запустить автоматическую синхронизацию по текущему аудиофайлу.",listOf(
                "Сохранить и синхронизировать" to {
                    if(lyricSearchCurrent(t,revision)&&plain.isNotBlank()){
                        if(commit(plain))libraryIndex.get(t.uri)?.let{autoSyncKnownLyrics(it)}
                    }
                },
                "Только сохранить текст" to {commit(plain)}
            ));return''','''            sheet("Найден текст без таймингов","Можно сохранить слова сейчас. Синхронизация по аудио — отдельное действие.",listOf(
                "Только сохранить текст" to {commit(plain)},
                "Сохранить и синхронизировать" to {
                    if(lyricSearchCurrent(t,revision)&&plain.isNotBlank()){
                        if(commit(plain))libraryIndex.get(t.uri)?.let{autoSyncKnownLyrics(it)}
                    }
                }
            ));return''')
print('PASS: list width, transient fast scroll, contiguous player actions, fresh resource snapshot, catalogue first')
