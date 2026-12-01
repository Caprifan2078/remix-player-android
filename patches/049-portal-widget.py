#!/usr/bin/env python3
from pathlib import Path
import sys,shutil,xml.etree.ElementTree as ET
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';res=root/'app/src/main/res'
def edit(path,a,b):
    s=path.read_text();assert s.count(a)==1,(path.name,a[:120],s.count(a));path.write_text(s.replace(a,b))
for name in ['MusicPortal.kt','HeadphoneBattery.kt']:shutil.copyfile(Path(__file__).parent/name,src/name)
manifest=root/'app/src/main/AndroidManifest.xml'
s=manifest.read_text()
permissions=''
for name,extra in [('BLUETOOTH',' android:maxSdkVersion="30"'),('BLUETOOTH_CONNECT','')]:
    if 'android.permission.'+name+'"' not in s:permissions+='    <uses-permission android:name="android.permission.'+name+'"'+extra+'/>\n'
if permissions:
    assert s.count('<application')==1
    s=s.replace('<application',permissions+'    <application',1)
    manifest.write_text(s)
(res/'drawable'/'remix_audio_output.xml').write_text('<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#00000000" android:strokeColor="#FFFFFFFF" android:strokeWidth="1.8" android:strokeLineCap="round" android:strokeLineJoin="round" android:pathData="M3,12 V10 A9,9 0 0 1 21,10 V12 M3,12 H7 V21 H5 A2,2 0 0 1 3,19 Z M21,12 H17 V21 H19 A2,2 0 0 0 21,19 Z"/></vector>')
p=src/'MainActivity.kt'
edit(p,'    private var pendingWidgetRoute:Pair<String,String>?=null',r'''    private var pendingAudioOutput=false
    private val batteryPermission=registerForActivityResult(ActivityResultContracts.RequestPermission()){granted->
        if(granted&&!isDestroyed)chooseHeadphoneForBattery()else toast("Без разрешения нельзя прочитать заряд")
    }
    private fun chooseHeadphoneForBattery(){
        if(!HeadphoneBattery.permitted(this)){
            if(Build.VERSION.SDK_INT>=31)batteryPermission.launch(android.Manifest.permission.BLUETOOTH_CONNECT)
            return
        }
        val devices=HeadphoneBattery.devices(this)
        if(devices.isEmpty()){toast("Совместимые сопряжённые BLE-наушники не найдены");return}
        android.app.AlertDialog.Builder(this).setTitle("Измерить заряд выбранных наушников")
            .setItems(devices.map{HeadphoneBattery.name(it)}.toTypedArray()){_,i->
                toast("Проверяем заряд через BLE…")
                HeadphoneBattery.read(this,devices[i]){result->if(!isDestroyed)toast(result)}
            }.setNegativeButton("Отмена",null).show()
    }
    private fun openOutputSwitcher(){
        if(Build.VERSION.SDK_INT>=34&&runCatching{android.media.MediaRouter2.getInstance(this).showSystemOutputSwitcher()}.getOrDefault(false))return
        runCatching{startActivity(Intent(android.provider.Settings.ACTION_BLUETOOTH_SETTINGS))}.onFailure{toast("Откройте настройки Bluetooth")}
    }
    private fun audioOutputSheet(){
        val measured=HeadphoneBattery.label()
        sheet("Аудиовыход",if(measured.isBlank())"Заряд не измерен. На Android 14+ откроется системный выбор аудиовыхода; на старых версиях — настройки Bluetooth." else measured+"\nПоследний замер, не обязательно активное устройство.",listOf(
            "Выбрать устройство воспроизведения" to {openOutputSwitcher()},
            "Проверить заряд наушников" to {chooseHeadphoneForBattery()},
            "Настройки Bluetooth" to {runCatching{startActivity(Intent(android.provider.Settings.ACTION_BLUETOOTH_SETTINGS))}.onFailure{toast("Настройки недоступны")};Unit}
        ))
    }
    private var pendingWidgetRoute:Pair<String,String>?=null''')
edit(p,'        if(route=="player"){screen="Плеер";pendingWidgetRoute=null;return}','        pendingAudioOutput=false\n        if(route=="output"){screen="Плеер";pendingWidgetRoute=null;pendingAudioOutput=true;return}\n        if(route=="player"){screen="Плеер";pendingWidgetRoute=null;return}')
edit(p,'    private fun consumeWidgetRoute(){\n        val p=controller?:return','    private fun consumeWidgetRoute(){\n        if(pendingAudioOutput){pendingAudioOutput=false;audioOutputSheet();return}\n        val p=controller?:return')
edit(p,'override fun onStop(){closeOnlineSample();','override fun onStop(){HeadphoneBattery.cancelRead();closeOnlineSample();')
edit(p,'override fun onDestroy(){closeOnlineSample();','override fun onDestroy(){HeadphoneBattery.cancelRead();closeOnlineSample();')
edit(p,'header.addView(iconButton(R.drawable.remix_plus,"Импорт"){addingTo=null;picker.launch(arrayOf("audio/*"))});root.addView(header)','header.addView(iconButton(R.drawable.remix_audio_output,"Аудиовыход и заряд"){audioOutputSheet()});header.addView(iconButton(R.drawable.remix_plus,"Импорт"){addingTo=null;picker.launch(arrayOf("audio/*"))});root.addView(header)')
edit(p,'header.addView(iconButton(R.drawable.remix_queue,"Очередь"){screen="Очередь";render()});body.addView(header)','header.addView(iconButton(R.drawable.remix_audio_output,"Аудиовыход и заряд"){audioOutputSheet()});header.addView(iconButton(R.drawable.remix_queue,"Очередь"){screen="Очередь";render()});body.addView(header)')
edit(p,'val artist=meta?.artist.orEmpty()','val artist=listOf(meta?.artist.orEmpty(),if(t!=null&&Presets.active!=Presets.all.first())Presets.active.name else "").filter{it.isNotBlank()}.joinToString(" · ")')
edit(p,'val names=listOf("Оригинал","Sped Up","Nightcore","Slowed + Reverb","Sped Up + Reverb","Nightcore Reverb","8D","Echo")','val names=listOf("Оригинал","Sped Up","Nightcore","Slowed + Reverb","Dreamwave","Dark Bass","Club Mix","Deep Space Motion","Phonk Drive")')
edit(p,'    private fun onlineDetails(entry:DiscoveryRank.Entry){',r'''    private fun musicPortal(title:String=onlineQuery,artist:String="",edition:String="",year:String=""){
        val sources=MusicPortal.sources(title,artist,edition,year)
        val q=listOf(artist,title,edition,year).filter{it.isNotBlank()}.joinToString(" · ")
        sheet("Музыкальный портал",if(q.isBlank())"Официальные страницы: прослушивание и доступные загрузки." else q+"\nОткроется сайт. Условия загрузки определяет автор или магазин.",sources.map{source->
            (source.name+" · "+source.description) to {openSearchPage(source.url)}
        }+listOf("Импортировать полученный аудиофайл" to {addingTo=null;picker.launch(arrayOf("audio/*"))}))
    }
    private fun onlineDetails(entry:DiscoveryRank.Entry){''')
edit(p,'        actions.add("Другие источники" to {onlineSourcesSheet()})','        actions.add("Музыкальный портал · эта версия" to {musicPortal(entry.title,entry.artist,entry.edition,MusicPortal.year(entry.date))})\n        actions.add("Другие источники" to {onlineSourcesSheet()})')
edit(p,'            val details=DiscoveryRank.label(entry).ifBlank{"Год и версия не указаны"}','            val details=listOf(MusicPortal.detail(entry.title,entry.edition,entry.date),entry.album).filter{it.isNotBlank()}.joinToString(" · ")')
edit(p,'        body.addView(btn("Источники и настройки"){sheet("Онлайн",actions=listOf(','        body.addView(btn("Музыкальный портал"){musicPortal(field.text.toString())}.apply{background=rounded(surface,12)})\n        body.addView(btn("Источники и настройки"){sheet("Онлайн",actions=listOf(')
# Native widget: preserve exact track-bound command checks, expose real seek buttons
# and add a single output route. Expanded rows retain their existing height.
A='http://schemas.android.com/apk/res/android'
ET.register_namespace('android',A)
def key(k):return '{'+A+'}'+k
def find(e,n):return next(x for x in e.iter() if x.get(key('id'),'').endswith('/'+n))
def setv(e,**attrs):
    for k,v in attrs.items():e.set(key(k),str(v))
for name in ('pulse_widget.xml','pulse_widget_expanded.xml','preview_pulse_widget.xml','preview_pulse_widget_speed.xml','preview_pulse_widget_mini.xml'):
    file=res/'layout'/name
    if not file.exists():continue
    tree=ET.parse(file);layout=tree.getroot();detail=find(layout,'widget_detail')
    for n in ('widget_back10','widget_forward10'):
        setv(find(layout,n),layout_width='44dp',layout_weight='0',layout_height='36dp',visibility='visible',textSize='11sp')
    out=find(layout,'widget_quarter')
    setv(out,layout_width='64dp',layout_weight='0',layout_height='36dp',visibility='visible',text='Выход',contentDescription='Аудиовыход и заряд',textSize='10sp')
    progress=find(layout,'widget_progress')
    setv(progress,layout_width='0dp',layout_weight='1',layout_height='28dp')
    detail.remove(progress);detail.insert(2,progress)
    setv(find(layout,'widget_middle'),visibility='gone')
    setv(find(layout,'widget_threequarters'),visibility='gone')
    ET.indent(layout,space='  ');tree.write(file,encoding='utf-8',xml_declaration=True)
p=src/'PulseWidget.kt'
edit(p,'val progress:Int=0)','val progress:Int=0,val battery:String="")')
edit(p,'            return if(p==null||p.mediaItemCount==0||MixerSession.active)State(null','            return (if(p==null||p.mediaItemCount==0||MixerSession.active)State(null')
edit(p,'if(p.duration>0)(1000.0*p.currentPosition/p.duration).toInt().coerceIn(0,1000) else 0)','if(p.duration>0)(1000.0*p.currentPosition/p.duration).toInt().coerceIn(0,1000) else 0)).copy(battery=HeadphoneBattery.label())')
edit(p,'            v.setTextViewText(R.id.widget_title,s.title);v.setTextViewText(R.id.widget_artist,s.artist)','            val detail=listOf(s.artist,s.preset.takeUnless{it=="Оригинал"}.orEmpty()).filter{it.isNotBlank()}.joinToString(" · ")\n            v.setTextViewText(R.id.widget_title,s.title);v.setTextViewText(R.id.widget_artist,detail)')
edit(p,'            v.setContentDescription(R.id.widget_title,listOf(s.title,s.artist).filter{it.isNotBlank()}.joinToString(" · "))','            v.setContentDescription(R.id.widget_title,listOf(s.title,detail).filter{it.isNotBlank()}.joinToString(" · "))')
edit(p,'visible(R.id.widget_detail,expanded&&s.ready&&s.seekable)','visible(R.id.widget_detail,expanded)')
edit(p,'            for(id in listOf(R.id.widget_back10,R.id.widget_forward10,R.id.widget_quarter,R.id.widget_middle,R.id.widget_threequarters,R.id.widget_fast,R.id.widget_night,R.id.widget_slow))visible(id,false)','            for(id in listOf(R.id.widget_middle,R.id.widget_threequarters,R.id.widget_fast,R.id.widget_night,R.id.widget_slow))visible(id,false)\n            visible(R.id.widget_back10,expanded&&s.ready&&s.seekable);visible(R.id.widget_forward10,expanded&&s.ready&&s.seekable);visible(R.id.widget_progress,expanded&&s.ready&&s.seekable);visible(R.id.widget_quarter,expanded)\n            v.setTextViewText(R.id.widget_quarter,if(s.battery.isBlank())"Выход" else s.battery.substringAfter(" · ").substringBefore(" "))\n            v.setContentDescription(R.id.widget_quarter,if(s.battery.isBlank())"Аудиовыход и заряд" else "Аудиовыход и заряд · "+s.battery)')
edit(p,'            for((id,action) in listOf(R.id.widget_speed80','            v.setOnClickPendingIntent(R.id.widget_quarter,open("output"))\n            for((id,action) in listOf(R.id.widget_speed80')
print("PASS: official music portal, explicit version/year labels, native routing, bounded optional headphone battery reading and restored direct widget seek")
