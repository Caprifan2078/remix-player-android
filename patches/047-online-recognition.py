#!/usr/bin/env python3
"""Explicit online recognition of a short clip with a user-supplied AudD token."""
from pathlib import Path
import sys, shutil
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';p=src/'MainActivity.kt'
s=p.read_text()
def replace(a,b):
    global s
    assert s.count(a)==1,(a[:120],s.count(a))
    s=s.replace(a,b)
replace('    private fun downloads(){\n        heading("Онлайн")',r'''    private fun identifyOnline(){
        if(stemBusy||onlineBusy||lyricsBusy||MixerSession.active){toast("Завершите текущую обработку или микшер");return}
        val track=current()?:return toast("Сначала выберите композицию в медиатеке")
        val id=track.uri
        val position=(controller?.currentPosition?:0L).coerceIn(0,86_400_000L)
        val duration=(controller?.duration?:0L).coerceAtLeast(0L)
        val clipStart=if(position<10000&&duration>40000)20000L else position
        val field=EditText(this).apply{
            hint="API-ключ AudD";setSingleLine();inputType=android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            filters=arrayOf(android.text.InputFilter.LengthFilter(200))
        }
        val panel=lyricSearchPanel()
        panel.addView(label("Распознавание по звуку · AudD",20,Color.WHITE,true))
        panel.addView(label(track.title,16,Color.WHITE,true))
        panel.addView(label("Сервис сравнит до 10 секунд выбранной песни со своим онлайн-каталогом. Фрагмент будет отправлен AudD. Полная песня, библиотека и история не передаются. Один запрос расходует лимит вашего ключа. Ключ не сохраняется.",13,muted))
        panel.addView(field)
        val dialog=android.app.Dialog(this)
        panel.addView(btn("Получить API-ключ"){openSearchPage("https://dashboard.audd.io/")})
        panel.addView(btn("Распознать один фрагмент"){
            val token=field.text.toString().trim()
            if(!OnlineAudioRecognition.validToken(token)){field.error="Введите действительный API-ключ";return@btn}
            if(current()?.uri!=id||stemBusy||onlineBusy){dialog.dismiss();toast("Композиция или состояние изменились");return@btn}
            field.text.clear();dialog.dismiss()
            stemWork("Распознавание песни в AudD…",{
                val wav=OnlineAudioRecognition.extractClip(this,Uri.parse(id),clipStart)
                try{updateWork("Поиск аудиоотпечатка…");OnlineAudioRecognition.recognize(wav,token)}finally{wav.fill(0)}
            }){hit->
                if(hit==null)toast("AudD не нашёл совпадение. Попробуйте другой фрагмент.")
                else{
                    val actions=mutableListOf<Pair<String,()->Unit>>()
                    if(current()?.uri==id)actions.add("Найти текст по распознанным данным" to {
                        val live=libraryIndex.get(id)
                        if(live==null||current()?.uri!=id)toast("Композиция изменилась")
                        else{screen="Текст";render();startLyricSearch(live,hit.title,hit.artist)}
                    })
                    actions.add("Найти песню в интернете" to {webSongSearch(hit.title,hit.artist,false)})
                    actions.add("Найти текст в интернете" to {webSongSearch(hit.title,hit.artist,true)})
                    sheet(hit.title,hit.artist+(if(hit.album.isNotBlank())"\n"+hit.album else "")+"\nСовпадение AudD. Исходные данные файла не изменены.",actions)
                }
            }
        }.apply{background=rounded(accent,12);setTextColor(bg)})
        panel.addView(btn("Отмена"){dialog.dismiss()})
        showLyricPanel(dialog,panel)
    }
    private fun downloads(){
        heading("Онлайн")
        body.addView(btn("Распознать текущую песню по звуку"){identifyOnline()})''')
replace('            actions.add(0,"Найти по названию и исполнителю…" to {manualLyricsSearch(track)})','            actions.add(0,"Найти по названию и исполнителю…" to {manualLyricsSearch(track)})\n            actions.add("Определить песню по звуку · онлайн" to {identifyOnline()})')
p.write_text(s)
shutil.copyfile(Path(__file__).parent/'OnlineAudioRecognition.kt',src/'OnlineAudioRecognition.kt')
print("PASS: explicit bounded audio identification using AudD and ephemeral user token")
