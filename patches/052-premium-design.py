#!/usr/bin/env python3
"""Shared vector icon family, six palettes and per-instance adaptive widget configuration."""
from pathlib import Path
import sys,shutil,re,xml.etree.ElementTree as ET
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';res=root/'app/src/main/res'
def edit(path,a,b):
    s=path.read_text();assert s.count(a)==1,(path.name,a[:120],s.count(a));path.write_text(s.replace(a,b))
for name in ['WidgetAppearance.kt','WidgetStyleActivity.kt']:shutil.copyfile(Path(__file__).parent/name,src/name)
A='http://schemas.android.com/apk/res/android'
ET.register_namespace('android',A)
def key(k):return '{'+A+'}'+k
def find(e,n):return next(x for x in e.iter() if x.get(key('id'),'').endswith('/'+n))
def setv(e,**attrs):
    for k,v in attrs.items():e.set(key(k),str(v))
draw=res/'drawable'
# Consistent 24dp family with rounded 1.65dp strokes and optical centering.
def vector(name,path,filled=False,size=24,color='#FFFFFFFF',stroke=1.65):
    (draw/(name+'.xml')).write_text(f'<vector xmlns:android="{A}" android:width="{size}dp" android:height="{size}dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="{color if filled else "#00000000"}" android:strokeColor="{color}" android:strokeWidth="{0 if filled else stroke}" android:strokeLineCap="round" android:strokeLineJoin="round" android:pathData="{path}"/></vector>')
icons={
'heart':('M12,20.5 L4.9,13.4 C1.5,10 3.2,5 7.5,5 C9.3,5 10.8,6 12,7.4 C13.2,6 14.7,5 16.5,5 C20.8,5 22.5,10 19.1,13.4 Z',False),
'heart_on':('M12,20.5 L4.9,13.4 C1.5,10 3.2,5 7.5,5 C9.3,5 10.8,6 12,7.4 C13.2,6 14.7,5 16.5,5 C20.8,5 22.5,10 19.1,13.4 Z',True),
'play':('M8,5.5 Q8,4.4 9,5 L19,11 Q20.5,12 19,13 L9,19 Q8,19.6 8,18.5 Z',True),
'pause':('M7.5,5 H9.5 Q10.5,5 10.5,6 V18 Q10.5,19 9.5,19 H7.5 Q6.5,19 6.5,18 V6 Q6.5,5 7.5,5 Z M14.5,5 H16.5 Q17.5,5 17.5,6 V18 Q17.5,19 16.5,19 H14.5 Q13.5,19 13.5,18 V6 Q13.5,5 14.5,5 Z',True),
'previous':('M5,6 Q4,6 4,7 V17 Q4,18 5,18 H6 Q7,18 7,17 V7 Q7,6 6,6 Z M19,5.5 L9,11 Q7.5,12 9,13 L19,18.5 Q20,19 20,18 V6 Q20,5 19,5.5 Z',True),
'next':('M19,6 Q20,6 20,7 V17 Q20,18 19,18 H18 Q17,18 17,17 V7 Q17,6 18,6 Z M5,5.5 L15,11 Q16.5,12 15,13 L5,18.5 Q4,19 4,18 V6 Q4,5 5,5.5 Z',True),
'menu':('M4,6 H20 M4,12 H16 M4,18 H20',False),
'more':('M12,5 A1.5,1.5 0 1 0 12,8 A1.5,1.5 0 1 0 12,5 M12,10.5 A1.5,1.5 0 1 0 12,13.5 A1.5,1.5 0 1 0 12,10.5 M12,16 A1.5,1.5 0 1 0 12,19 A1.5,1.5 0 1 0 12,16',True),
'queue':('M4,5.5 H20 M4,10.5 H20 M4,15.5 H12 M4,20 H12 M16,14 L21,17 L16,20 Z',False),
'versions':('M4,10 V14 M8,6 V18 M12,3 V21 M16,7 V17 M20,10 V14',False),
'effects':('M5,4 V20 M12,4 V20 M19,4 V20 M3,8 H7 M10,15 H14 M17,10 H21',False),
'settings':('M12,8 A4,4 0 1 0 12,16 A4,4 0 1 0 12,8 M12,2 V4 M12,20 V22 M2,12 H4 M20,12 H22 M5,5 L6.5,6.5 M17.5,17.5 L19,19 M5,19 L6.5,17.5 M17.5,6.5 L19,5',False),
'lyrics':('M5,4 H19 Q21,4 21,6 V15 Q21,17 19,17 H11 L5,21 V17 H5 Q3,17 3,15 V6 Q3,4 5,4 Z M7,8 H17 M7,12 H14',False),
'filter':('M4,6 H20 M7,12 H17 M10,18 H14',False),
'folder':('M3,7 Q3,5 5,5 H10 L12,7 H19 Q21,7 21,9 V18 Q21,20 19,20 H5 Q3,20 3,18 Z',False),
'download':('M12,3 V15 M7,10 L12,15 L17,10 M4,17 V20 Q4,21 5,21 H19 Q20,21 20,20 V17',False),
'music':('M9,17 V6 L20,4 V15 M9,17 C9,21 3,22 3,18 C3,15 7,14 9,16 M20,15 C20,19 14,20 14,16 C14,13 18,12 20,14',False),
'search':('M10.5,4 A6.5,6.5 0 1 0 10.5,17 A6.5,6.5 0 1 0 10.5,4 M15.5,15.5 L21,21',False),
'close':('M6,6 L18,18 M18,6 L6,18',False),
'back':('M20,12 H4 M10,6 L4,12 L10,18',False),
'plus':('M12,4 V20 M4,12 H20',False),
'audio_output':('M4,13 V10 A8,8 0 0 1 20,10 V13 M4,13 Q4,11 6,11 H7 Q9,11 9,13 V19 Q9,21 7,21 H6 Q4,21 4,19 Z M20,13 Q20,11 18,11 H17 Q15,11 15,13 V19 Q15,21 17,21 H18 Q20,21 20,19 Z',False)
}
for name,(path,filled) in icons.items():vector('remix_'+name,path,filled)
# Earbuds: asymmetric earpiece + soft stem + small acoustic vent, not abstract rectangles.
vector('widget_battery_left','M11,3 C6,3 4,6 4,10 C4,14 7,16 11,16 H12 V21 H16 V11 C19,8 16,3 11,3 Z M7,8 L7,11',size=18,color='#FFF4F0FF',stroke=1.5)
vector('widget_battery_right','M13,3 C18,3 20,6 20,10 C20,14 17,16 13,16 H12 V21 H8 V11 C5,8 8,3 13,3 Z M17,8 L17,11',size=18,color='#FFF4F0FF',stroke=1.5)
vector('widget_battery_case','M4,8 Q4,4 8,4 H16 Q20,4 20,8 V17 Q20,21 16,21 H8 Q4,21 4,17 Z M4,10 H20 M11,15 H13',size=19,color='#FFF4F0FF',stroke=1.5)
vector('widget_battery_single','M7,4 C3,4 2,7 3,10 Q4,13 7,13 H8 V20 H11 V9 Q11,4 7,4 Z M17,4 C21,4 22,7 21,10 Q20,13 17,13 H16 V20 H13 V9 Q13,4 17,4 Z',size=19,color='#FFF4F0FF',stroke=1.5)
palettes=[('171421','282036','D0BDFF'),('101115','22242A','F1F1F3'),('0C1C29','17344A','87D8FF'),('0F201C','1B382F','A1EAC7'),('241A12','3B2A1D','FFD29A'),('251620','3C2331','FFB9D2')]
for i,(base,edge,accent) in enumerate(palettes):
    (draw/f'widget_theme_{i}.xml').write_text(f'<shape xmlns:android="{A}" android:shape="rectangle"><solid android:color="#FF{base}"/><corners android:radius="22dp"/></shape>')
    (draw/f'widget_chip_{i}.xml').write_text(f'<shape xmlns:android="{A}" android:shape="rectangle"><solid android:color="#FF{edge}"/><corners android:radius="12dp"/></shape>')
    # Solid, round play control with a palette-appropriate dark transport glyph.
    (draw/f'widget_play_bg_{i}.xml').write_text(f'<shape xmlns:android="{A}" android:shape="rectangle"><solid android:color="#FF{accent}"/><corners android:radius="24dp"/></shape>')
    vector('widget_play_'+str(i),icons['play'][0],True,color='#FF'+base)
    vector('widget_pause_'+str(i),icons['pause'][0],True,color='#FF'+base)
    (draw/f'widget_active_{i}.xml').write_text(f'<shape xmlns:android="{A}" android:shape="rectangle"><solid android:color="#FF{accent}"/><corners android:radius="12dp"/></shape>')
# Use the same premium vector transport icons in all existing home-widget layouts.
for file in (res/'layout').glob('*pulse_widget*.xml'):
    tree=ET.parse(file);layout=tree.getroot()
    setv(layout,id='@+id/widget_root',background='@drawable/widget_theme_0')
    for n,icon in [('widget_prev','previous'),('widget_play','play'),('widget_next','next')]:
        setv(find(layout,n),src='@drawable/remix_'+icon)
    setv(find(layout,'widget_title'),fontFamily='sans-serif-medium',includeFontPadding='false')
    setv(find(layout,'widget_artist'),fontFamily='sans-serif',includeFontPadding='false')
    single=find(layout,'widget_quarter');setv(single,drawableStart='@drawable/widget_battery_single',drawablePadding='3dp',text='—%',layout_width='60dp',layout_height='28dp')
    # The progress bar is neutral; palette accent is used in selected chips and text.
    setv(find(layout,'widget_progress'),progressTint='#FFF5F2FF',progressBackgroundTint='#55FFFFFF')
    # The larger layout keeps explicit ten-second controls alongside its timeline.
    for n,label,description in (('widget_back10','−10','Назад на 10 секунд'),('widget_forward10','+10','Вперёд на 10 секунд')):
        setv(find(layout,n),text=label,contentDescription=description,layout_width='40dp',layout_height='28dp',textSize='11sp')

    for name in ('widget_battery_left','widget_battery_right','widget_battery_case'):
        setv(find(layout,name),textSize='11sp')
    ET.indent(layout,space='  ');tree.write(file,encoding='utf-8',xml_declaration=True)
# Distinct geometries with the same complete ID contract and transport actions.
for variant in ('cover','battery','effects'):
    tree=ET.parse(res/'layout'/'pulse_widget_expanded.xml');layout=tree.getroot()
    header=layout[0];right=next(x for x in header if x.tag=='LinearLayout')
    if variant=='cover':
        setv(header,layout_height='88dp')
        setv(right,layout_height='88dp')
        setv(find(layout,'widget_art'),layout_width='80dp',layout_height='80dp')
        setv(right[0],layout_height='40dp')
        setv(right[1],layout_height='48dp')
        for child in right[1]:setv(child,layout_height='48dp')
    elif variant=='battery':
        parts=find(layout,'widget_battery_parts')
        setv(parts,layout_height='42dp')
        for item in parts:
            item.attrib.pop(key('drawableStart'),None)
            name=item.get(key('id')).split('_')[-1]
            setv(item,layout_height='42dp',drawableTop='@drawable/widget_battery_'+name,drawablePadding='0dp',textSize='13sp',gravity='center')
    elif variant=='effects':
        effects=find(layout,'widget_effects')
        setv(effects,layout_height='42dp')
        for child in effects:setv(child,layout_height='42dp',textSize='11sp')
    ET.indent(layout,space='  ');tree.write(res/'layout'/('pulse_widget_'+variant+'.xml'),encoding='utf-8',xml_declaration=True)
# Configuration Activity follows Android's per-widget protocol, defaults are optional
# on Android 12+; existing Android 8-11 hosts can configure on placement.
manifest=root/'app/src/main/AndroidManifest.xml'
edit(manifest,'    </application>','''        <activity android:name=".WidgetStyleActivity" android:exported="true" android:label="Стиль виджета" android:theme="@android:style/Theme.Material.NoActionBar">
            <intent-filter><action android:name="android.appwidget.action.APPWIDGET_CONFIGURE"/></intent-filter>
        </activity>
    </application>''')
for name in ('pulse_widget_info.xml','pulse_widget_speed_info.xml','pulse_widget_mini_info.xml'):
    file=res/'xml'/name;tree=ET.parse(file);layout=tree.getroot()
    setv(layout,configure='app.remix.player.WidgetStyleActivity',widgetFeatures='reconfigurable|configuration_optional')
    tree.write(file,encoding='utf-8',xml_declaration=True)
p=src/'PulseWidget.kt'
edit(p,'override fun onDeleted(context:Context,appWidgetIds:IntArray){super.onDeleted(context,appWidgetIds);requestCover(context)}','override fun onDeleted(context:Context,appWidgetIds:IntArray){super.onDeleted(context,appWidgetIds);appWidgetIds.forEach{WidgetAppearanceStore.remove(context,it)};requestCover(context)}')
edit(p,'        fun refresh(context:Context){SystemMediaControls.refreshAttached();publish(context)}','''        fun refresh(context:Context){SystemMediaControls.refreshAttached();publish(context)}
        fun refreshAppearance(context:Context,id:Int){
            val manager=AppWidgetManager.getInstance(context)
            if(id in widgetIds(context,manager)){render(context,manager,id);requestCover(context)}
        }
        fun installedWidgets(context:Context):List<Int> = widgetIds(context,AppWidgetManager.getInstance(context))
        internal fun previewAppearance(context:Context,config:WidgetAppearance.Config,width:Int,height:Int):RemoteViews=build(context,State("preview","Midnight Drive","Remix Player",true,true,true,true,"Nightcore + Bass",1.35f,true,420,parts=BatteryComponents.Reading(left=91,right=82,case=43,split=true)),WidgetPolicy.size(width,height),width>=180,config)
        internal fun testAppearance(context:Context,width:Int,height:Int,config:WidgetAppearance.Config):RemoteViews=build(context,State("qa-track","QA Track","QA Artist",true,true,true,true,"Nightcore + Bass",1.35f,true,420,parts=BatteryComponents.Reading(left=91,right=82,case=43,split=true)),WidgetPolicy.size(width,height),width>=180,config)''')
s=p.read_text()
start=s.index('        private fun render(context:Context,manager:AppWidgetManager,id:Int){')
end=s.index('        internal fun testView(',start)
segment=s[start:end]
segment=segment.replace('val s=state()','val s=state();val config=WidgetAppearanceStore.read(context,id)')
# Add config only in render's existing five build calls.
segment,n=re.subn(r'build\(context,s,WidgetPolicy\.Size\.COMPACT,(false|true)\)',r'build(context,s,WidgetPolicy.Size.COMPACT,\1,config)',segment)
assert n==2,n
for size in ('MIX','STUDIO'):
    anchor='build(context,s,WidgetPolicy.Size.'+size+')'
    assert segment.count(anchor)==1
    segment=segment.replace(anchor,'build(context,s,WidgetPolicy.Size.'+size+',true,config)')
anchor='build(context,s,selected,width>=180)'
assert segment.count(anchor)==1
segment=segment.replace(anchor,'build(context,s,selected,width>=180,config)')
p.write_text(s[:start]+segment+s[end:])
edit(p,'private fun build(context:Context,s:State,size:WidgetPolicy.Size,compactTransport:Boolean=true):RemoteViews{','private fun build(context:Context,s:State,size:WidgetPolicy.Size,compactTransport:Boolean=true,config:WidgetAppearance.Config=WidgetAppearance.Config()):RemoteViews{')
edit(p,'            val studio=size==WidgetPolicy.Size.STUDIO','            val studio=size==WidgetPolicy.Size.STUDIO\n            val rows=WidgetAppearance.rows(config,expanded,studio)\n            val colors=WidgetAppearance.palettes[config.palette]\n            val accentColor=android.graphics.Color.parseColor(colors.accent)\n            val textColor=android.graphics.Color.parseColor(colors.text)\n            val mutedColor=android.graphics.Color.parseColor(colors.muted)\n            val baseColor=android.graphics.Color.parseColor(colors.base)\n            val backgrounds=intArrayOf(R.drawable.widget_theme_0,R.drawable.widget_theme_1,R.drawable.widget_theme_2,R.drawable.widget_theme_3,R.drawable.widget_theme_4,R.drawable.widget_theme_5)\n            val chips=intArrayOf(R.drawable.widget_chip_0,R.drawable.widget_chip_1,R.drawable.widget_chip_2,R.drawable.widget_chip_3,R.drawable.widget_chip_4,R.drawable.widget_chip_5)\n            val active=intArrayOf(R.drawable.widget_active_0,R.drawable.widget_active_1,R.drawable.widget_active_2,R.drawable.widget_active_3,R.drawable.widget_active_4,R.drawable.widget_active_5)')
edit(p,'val v=RemoteViews(context.packageName,if(expanded)R.layout.pulse_widget_expanded else R.layout.pulse_widget)',r'''val layout=if(!expanded)R.layout.pulse_widget else when(config.format){
                WidgetAppearance.Format.COVER->if(studio)R.layout.pulse_widget_cover else R.layout.pulse_widget_expanded
                WidgetAppearance.Format.BATTERY->if(studio)R.layout.pulse_widget_battery else R.layout.pulse_widget_expanded
                WidgetAppearance.Format.EFFECTS->R.layout.pulse_widget_effects
                else->R.layout.pulse_widget_expanded
            }
            val v=RemoteViews(context.packageName,layout)''')
edit(p,'            val flags=PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT','            v.setInt(R.id.widget_root,"setBackgroundResource",backgrounds[config.palette])\n            v.setTextColor(R.id.widget_title,textColor);v.setTextColor(R.id.widget_artist,mutedColor)\n            v.setInt(R.id.widget_play,"setBackgroundResource",intArrayOf(R.drawable.widget_play_bg_0,R.drawable.widget_play_bg_1,R.drawable.widget_play_bg_2,R.drawable.widget_play_bg_3,R.drawable.widget_play_bg_4,R.drawable.widget_play_bg_5)[config.palette])\n            v.setTextColor(R.id.widget_quarter,accentColor)\n            if(android.os.Build.VERSION.SDK_INT>=31){v.setColorStateList(R.id.widget_progress,\"setProgressTintList\",android.content.res.ColorStateList.valueOf(accentColor))}\n            val flags=PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT')
edit(p,'if(s.playing)android.R.drawable.ic_media_pause else android.R.drawable.ic_media_play','if(s.playing)intArrayOf(R.drawable.widget_pause_0,R.drawable.widget_pause_1,R.drawable.widget_pause_2,R.drawable.widget_pause_3,R.drawable.widget_pause_4,R.drawable.widget_pause_5)[config.palette] else intArrayOf(R.drawable.widget_play_0,R.drawable.widget_play_1,R.drawable.widget_play_2,R.drawable.widget_play_3,R.drawable.widget_play_4,R.drawable.widget_play_5)[config.palette]')
edit(p,'visible(R.id.widget_art,expanded)','visible(R.id.widget_art,rows.art)')
edit(p,'visible(R.id.widget_artist,expanded&&!largeText)','visible(R.id.widget_artist,rows.artist&&!largeText)')
edit(p,'visible(R.id.widget_effects,expanded&&s.ready);visible(R.id.widget_studio,studio&&s.ready);visible(R.id.widget_detail,expanded)','visible(R.id.widget_effects,rows.effects&&s.ready);visible(R.id.widget_studio,rows.studio&&s.ready);visible(R.id.widget_detail,expanded&&(rows.seek||rows.battery))')
edit(p,'visible(R.id.widget_progress,expanded&&s.ready&&s.seekable);visible(R.id.widget_quarter,expanded&&!s.parts.split)','visible(R.id.widget_progress,rows.seek&&s.ready&&s.seekable);visible(R.id.widget_quarter,rows.battery&&!s.parts.split)')
edit(p,'v.setTextViewText(R.id.widget_quarter,"🎧 "+BatteryComponents.format(s.parts.single))','v.setTextViewText(R.id.widget_quarter,BatteryComponents.format(s.parts.single))')
# Hidden by patch 050; these actions already have track-bound pending intents.
edit(p,'visible(R.id.widget_back10,false);visible(R.id.widget_forward10,false)','visible(R.id.widget_back10,studio&&rows.seek&&s.ready&&s.seekable);visible(R.id.widget_forward10,studio&&rows.seek&&s.ready&&s.seekable)')
edit(p,'            v.setTextColor(R.id.widget_quarter,accentColor)','            v.setTextColor(R.id.widget_quarter,accentColor)\n            for(id in listOf(R.id.widget_back10,R.id.widget_forward10)){v.setTextColor(id,textColor);v.setInt(id,"setBackgroundResource",chips[config.palette])}')
edit(p,'visible(R.id.widget_battery_parts,expanded&&s.parts.split)','visible(R.id.widget_battery_parts,rows.battery&&s.parts.split)')
edit(p,'v.setTextViewText(id,BatteryComponents.format(percent))','v.setTextViewText(id,BatteryComponents.format(percent));v.setTextColor(id,accentColor)')
edit(p,'if(selected)R.drawable.pulse_widget_chip_active else R.drawable.pulse_widget_chip','if(selected)active[config.palette] else chips[config.palette]')
edit(p,'if(selected)0xff171126.toInt() else 0xffe9e4ff.toInt()','if(selected)baseColor else textColor')
edit(p,'if(WidgetPolicy.effects[action]==s.preset)R.drawable.pulse_widget_chip_active else R.drawable.pulse_widget_chip','if(WidgetPolicy.effects[action]==s.preset)active[config.palette] else chips[config.palette]')
edit(p,'if(WidgetPolicy.effects[action]==s.preset)0xff171126.toInt() else 0xffe9e4ff.toInt()','if(WidgetPolicy.effects[action]==s.preset)baseColor else textColor')
# Provide a discoverable editor for existing widgets, including older launchers.
p=src/'MainActivity.kt'
edit(p,'    private fun audioOutputSheet(){',r'''    private fun widgetStyles(){
        val manager=android.appwidget.AppWidgetManager.getInstance(this)
        val ids=PulseWidget.installedWidgets(this)
        val actions=ids.mapIndexed{i,id->
            val info=manager.getAppWidgetInfo(id)
            val config=WidgetAppearanceStore.read(this,id)
            val name=info?.label?:"Remix"
            (name+" · "+(i+1)+" · "+WidgetAppearance.palettes[config.palette].name) to {
                startActivity(Intent(this,WidgetStyleActivity::class.java).putExtra(android.appwidget.AppWidgetManager.EXTRA_APPWIDGET_ID,id))
            }
        }
        sheet("Оформление виджетов",if(ids.isEmpty())"Добавьте Remix-виджет на рабочий стол. Затем выберите палитру, формат и элементы." else "Каждый виджет имеет собственные настройки.",actions+listOf("Закрыть" to {}))
    }
    private fun audioOutputSheet(){''')
edit(p,'panel.addView(btn("Настройки и память"){closeDrawer();screen="Настройки";render()}.apply{decorateNav(this,R.drawable.remix_settings)})','panel.addView(btn("Настройки и память"){closeDrawer();screen="Настройки";render()}.apply{decorateNav(this,R.drawable.remix_settings)})\n        panel.addView(btn("Оформление виджетов"){closeDrawer();widgetStyles()}.apply{decorateNav(this,R.drawable.remix_versions)})')
# Replace the last emoji headphone chip in the application header.
edit(p,'val text=if(parts.split)parts.compact() else "🎧 "+parts.compact()','val text=parts.compact()')
edit(p,'private fun audioOutputChip():Button=btn(HeadphoneBattery.components().let{if(it.split)it.compact()else "🎧 "+it.compact()}){audioOutputSheet()}.apply{','private fun audioOutputChip():Button=btn(HeadphoneBattery.components().compact()){audioOutputSheet()}.apply{')
edit(p,'width=dp(if(parts.split)144 else 72)','width=dp(if(parts.split)144 else 76)')
edit(p,'layoutParams=LinearLayout.LayoutParams(dp(if(HeadphoneBattery.components().split)144 else 72),dp(48));setPadding(0,0,0,0);setSingleLine();textSize=12f','''layoutParams=LinearLayout.LayoutParams(dp(if(HeadphoneBattery.components().split)144 else 76),dp(48));setPadding(dp(6),0,dp(6),0);setSingleLine();textSize=11f
        val glyph=getDrawable(R.drawable.widget_battery_single)?.mutate()?.apply{setTint(accent);setBounds(0,0,dp(18),dp(18))}
        setCompoundDrawables(glyph,null,null,null);compoundDrawablePadding=dp(3)''')
# Restore consistent input styling lost when the library switched to ListView.
edit(p,'        val searchRow=row()\n        val search=EditText(this).apply{hint="Поиск музыки";contentDescription="Поиск по песне, исполнителю, альбому или ремиксу";setSingleLine();setText(query)}','''        val searchRow=row().apply{background=rounded(surface,16);setPadding(dp(10),0,dp(4),0)}
        val search=EditText(this).apply{hint="Поиск музыки";contentDescription="Поиск по песне, исполнителю, альбому или ремиксу";setSingleLine();setText(query);textSize=15f;setTextColor(Color.WHITE);setHintTextColor(muted);background=null;minimumHeight=dp(48);val glyph=getDrawable(R.drawable.remix_search)?.mutate()?.apply{setTint(muted);setBounds(0,0,dp(20),dp(20))};setCompoundDrawables(glyph,null,null,null);compoundDrawablePadding=dp(8)}''')
# Online discovery receives the same icon treatment instead of font-note glyphs.
edit(p,'val tile=label("♫",22,accent,true).apply{gravity=Gravity.CENTER;background=rounded(bg,12);contentDescription="Аудиозапись"}','''val tile=ImageView(this).apply{
                background=rounded(bg,14);setImageResource(R.drawable.remix_music);setColorFilter(accent);scaleType=ImageView.ScaleType.CENTER_INSIDE;setPadding(dp(13),dp(13),dp(13),dp(13));contentDescription="Аудиозапись"
            }''')
edit(p,'val field=EditText(this).apply{hint="Песня, артист, версия или год";contentDescription="Поиск музыки онлайн";setSingleLine();setText(onlineQuery);filters=arrayOf(android.text.InputFilter.LengthFilter(200))}','''val field=EditText(this).apply{hint="Песня, артист, версия или год";contentDescription="Поиск музыки онлайн";setSingleLine();setText(onlineQuery);filters=arrayOf(android.text.InputFilter.LengthFilter(200));textSize=15f;setTextColor(Color.WHITE);setHintTextColor(muted);minimumHeight=dp(48);setPadding(dp(10),0,dp(8),0);background=rounded(surface,16)}''')
print("PASS: cohesive vector family, six widget palettes, seven adaptive formats, independent preferences and native configuration")

# QA83: use available widget height rather than centering a small fixed stack.
# RemoteViews supports tap regions, not a native draggable SeekBar.
for file in (res/'layout').glob('*pulse_widget*.xml'):
    tree=ET.parse(file);layout=tree.getroot()
    header=layout[0]
    detail=find(layout,'widget_detail')
    parts=find(layout,'widget_battery_parts')
    output=find(layout,'widget_quarter')
    progress=find(layout,'widget_progress')
    # The single battery and split battery presentations share one row.
    detail.remove(output)
    idx=list(layout).index(parts)
    layout.remove(parts)
    outrow=ET.Element('FrameLayout')
    setv(outrow,id='@+id/widget_output_row',layout_width='match_parent',layout_height='42dp' if file.name=='pulse_widget_battery.xml' else '24dp',visibility='gone')
    setv(output,layout_width='match_parent',layout_height='match_parent',layout_marginEnd='0dp',background='@android:color/transparent',gravity='center',drawablePadding='4dp')
    setv(parts,layout_width='match_parent',layout_height='match_parent')
    outrow.append(output);outrow.append(parts);layout.insert(idx,outrow)
    # A continuous progress indicator with eleven track-bound tap zones and a separate exact-seek button.
    pos=list(detail).index(progress)
    detail.remove(progress)
    stack=ET.Element('FrameLayout')
    setv(stack,id='@+id/widget_seek_track',layout_width='0dp',layout_weight='1',layout_height='28dp',visibility='gone')
    setv(progress,layout_width='match_parent',layout_height='match_parent',layout_weight='0',progressDrawable='@drawable/widget_seek_progress',minHeight='8dp',maxHeight='8dp')
    stack.append(progress)
    targets=ET.SubElement(stack,'LinearLayout')
    setv(targets,id='@+id/widget_seek_targets',layout_width='match_parent',layout_height='match_parent',orientation='horizontal')
    for i in range(11):
        cell=ET.SubElement(targets,'TextView')
        setv(cell,id='@+id/widget_tap_'+str(i),layout_width='0dp',layout_weight='1',layout_height='match_parent',gravity='center',text='',contentDescription='Перейти к '+str(i*10)+'% трека',background='@android:color/transparent')
    detail.insert(pos,stack)
    exact=ET.SubElement(detail,'TextView')
    setv(exact,id='@+id/widget_seek_exact',layout_width='44dp',layout_height='28dp',gravity='center',text='Точно',textSize='10sp',textColor='#FFFFFFFF',contentDescription='Открыть ползунок точной перемотки',visibility='gone',background='@drawable/widget_chip_0')
    # Expanded widget header stretches, so larger launcher slots no longer contain blank bands.
    if header.get(key('layout_height'))!='48dp':
        setv(layout,gravity='top',paddingTop='4dp',paddingBottom='4dp')
        setv(header,layout_height='0dp',layout_weight='1',gravity='center_vertical')
        right=next(x for x in header if x.tag=='LinearLayout')
        setv(right,layout_height='match_parent',gravity='center_vertical')
        setv(right[0],layout_height='0dp',layout_weight='1',gravity='center_vertical')
        setv(right[1],layout_height='40dp')
        for child in right[1]:setv(child,layout_height='40dp',padding='8dp')
        cover_mode=file.name=='pulse_widget_cover.xml'
        art_size='80dp' if cover_mode else '60dp'
        setv(find(layout,'widget_art'),layout_width=art_size,layout_height=art_size)
        setv(find(layout,'widget_title'),textSize='16sp' if cover_mode else '14sp',maxLines='1')
        setv(find(layout,'widget_artist'),textSize='12sp' if cover_mode else '11sp')
    for n,label,desc in [('widget_speed80','Slow+Rev','Slowed + Reverb'),('widget_speed100','Original','Оригинал'),('widget_speed125','Fast+Bass','Sped Up + Bass'),('widget_speed150','Night+Bass','Nightcore + Bass')]:
        setv(find(layout,n),text=label,contentDescription=desc,textSize='10sp')
    ET.indent(layout,space='  ');tree.write(file,encoding='utf-8',xml_declaration=True)
(draw/'widget_seek_progress.xml').write_text(f'''<layer-list xmlns:android="{A}">
 <item android:id="@android:id/background" android:height="4dp" android:gravity="center_vertical"><shape><solid android:color="#55FFFFFF"/><corners android:radius="2dp"/></shape></item>
 <item android:id="@android:id/progress"><scale android:scaleWidth="100%" android:scaleGravity="left|center_vertical"><layer-list>
  <item android:height="4dp" android:gravity="center_vertical"><shape><solid android:color="#FFD0BDFF"/><corners android:radius="2dp"/></shape></item>
  <item android:width="8dp" android:height="8dp" android:gravity="right|center_vertical"><shape android:shape="oval"><solid android:color="#FFD0BDFF"/></shape></item>
 </layer-list></scale></item>
</layer-list>''')
p=src/'PulseWidget.kt'
edit(p,'            val detail=listOf(s.artist,s.preset.takeUnless{it=="Оригинал"}.orEmpty()).filter{it.isNotBlank()}.joinToString(" · ")',r'''            val meta=LyricsMatch.query(s.title,s.artist)
            val detail=listOf(meta.artist,s.preset).filter{it.isNotBlank()}.joinToString(" · ")''')
edit(p,'v.setTextViewText(R.id.widget_title,s.title);v.setTextViewText(R.id.widget_artist,detail)','v.setTextViewText(R.id.widget_title,meta.title.ifBlank{s.title});v.setTextViewText(R.id.widget_artist,detail)')
edit(p,'visible(R.id.widget_detail,expanded&&(rows.seek||rows.battery))','visible(R.id.widget_detail,rows.seek&&s.ready&&s.seekable)')
edit(p,'            v.setContentDescription(R.id.widget_progress,"Открыть точную перемотку песни")',r'''            val canSeek=rows.seek&&s.ready&&s.seekable
            visible(R.id.widget_seek_track,canSeek)
            visible(R.id.widget_seek_exact,canSeek)
            visible(R.id.widget_output_row,rows.battery)
            v.setTextColor(R.id.widget_seek_exact,textColor)
            v.setInt(R.id.widget_seek_exact,"setBackgroundResource",chips[config.palette])
            v.setOnClickPendingIntent(R.id.widget_seek_exact,open("seek"))
            val tapIds=intArrayOf(R.id.widget_tap_0,R.id.widget_tap_1,R.id.widget_tap_2,R.id.widget_tap_3,R.id.widget_tap_4,R.id.widget_tap_5,R.id.widget_tap_6,R.id.widget_tap_7,R.id.widget_tap_8,R.id.widget_tap_9,R.id.widget_tap_10)
            for((i,id) in tapIds.withIndex()){
                v.setContentDescription(id,"Перейти к "+(i*10)+"% трека")
                v.setOnClickPendingIntent(id,command("seek"+(i*10)))
            }
            v.setContentDescription(R.id.widget_progress,"Открыть точную перемотку песни")''')
# The buttons describe the exact preset, not a misleading shortened name.
edit(p,'val selected=WidgetPolicy.effects[action]==s.preset','''val selected=WidgetPolicy.effects[action]==s.preset
                v.setContentDescription(id,(if(selected)"Активно: " else "Включить: ")+(WidgetPolicy.effects[action]?:"Оригинал"))''')
print("PASS: adaptive expanded widget, explicit effect labels and direct ten-percent seek regions")

# Opt in at the narrow Media3 bridge only; retain all other lint checks.
p=src/'PulseWidget.kt'
edit(p,'        fun refresh(context:Context){SystemMediaControls.refreshAttached();publish(context)}','        @androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)\n        fun refresh(context:Context){SystemMediaControls.refreshAttached();publish(context)}')

# The checkpoint also invokes the opted-in Media3 bridge.
p=src/'PulseWidget.kt'
edit(p,'        fun progressCheckpoint(context:Context){','        @androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)\n        fun progressCheckpoint(context:Context){')

# QA98: widget artwork is opt-in by format; do not decode or transmit it for
# disabled artwork configurations. Keep all existing responsive sizes.
p=src/'PulseWidget.kt'
edit(p,'''            val artworkWidgets=manager.getAppWidgetIds(ComponentName(context,PulseWidget::class.java)).isNotEmpty()||
                manager.getAppWidgetIds(ComponentName(context,PulseSpeedWidget::class.java)).isNotEmpty()''',r'''            val artworkWidgets=artworkIds(context,manager).isNotEmpty()''')
edit(p,'''        private fun requestCover(context:Context){''',r'''        private fun artworkIds(context:Context,manager:AppWidgetManager):List<Int>{
            val ids=manager.getAppWidgetIds(ComponentName(context,PulseWidget::class.java))+
                manager.getAppWidgetIds(ComponentName(context,PulseSpeedWidget::class.java))
            return ids.distinct().filter{WidgetAppearance.needsArtwork(WidgetAppearanceStore.read(context,it),false)}
        }
        private fun requestCover(context:Context){''')
edit(p,'''                        val artworkIds=manager.getAppWidgetIds(ComponentName(app,PulseWidget::class.java))+
                            manager.getAppWidgetIds(ComponentName(app,PulseSpeedWidget::class.java))
                        artworkIds.distinct().forEach{render(app,manager,it)}''','''                        artworkIds(app,manager).forEach{render(app,manager,it)}''')
edit(p,'val art=cover.takeIf{expanded&&s.id!=null&&coverId==s.id}','val art=cover.takeIf{rows.art&&s.id!=null&&coverId==s.id}')
# Do not display the old project name or a fake original preset for an empty queue.
edit(p,'State(null,"Pulse","Откройте плеер",false,false,false,false,"Оригинал")','State(null,"REMIX","Откройте плеер",false,false,false,false,"Оригинал")')
edit(p,'val detail=listOf(meta.artist,s.preset).filter{it.isNotBlank()}.joinToString(" · ")','val detail=if(s.id==null)meta.artist else listOf(meta.artist,s.preset.takeUnless{it=="Оригинал"}.orEmpty()).filter{it.isNotBlank()}.joinToString(" · ")')
# Restore real track times in Studio-size widgets, using existing 5s checkpoint.
edit(p,'val parts:BatteryComponents.Reading=BatteryComponents.Reading())','val parts:BatteryComponents.Reading=BatteryComponents.Reading(),val positionMs:Long=0L,val durationMs:Long=0L)')
edit(p,'.copy(battery=HeadphoneBattery.label(),parts=HeadphoneBattery.components())','.copy(battery=HeadphoneBattery.label(),parts=HeadphoneBattery.components(),positionMs=p?.currentPosition?:0L,durationMs=p?.duration?:0L)')
for file in (res/'layout').glob('*pulse_widget*.xml'):
    tree=ET.parse(file);layout=tree.getroot();detail=find(layout,'widget_detail')
    idx=list(layout).index(detail)
    times=ET.Element('TextView')
    setv(times,id='@+id/widget_times',layout_width='match_parent',layout_height='16dp',gravity='center',textSize='10sp',visibility='gone',includeFontPadding='false',textColor='#FFC4BDD3')
    layout.insert(idx+1,times)
    ET.indent(layout,space='  ');tree.write(file,encoding='utf-8',xml_declaration=True)
edit(p,'            visible(R.id.widget_seek_track,canSeek)','''            visible(R.id.widget_seek_track,canSeek)
            visible(R.id.widget_times,studio&&canSeek&&s.durationMs>0)
            v.setTextViewText(R.id.widget_times,WidgetAppearance.timeLabel(s.positionMs,s.durationMs))
            v.setTextColor(R.id.widget_times,mutedColor)''')
print("PASS: artwork-aware widget decoding, clean idle title and bounded Studio playback timestamps")

# Align provider-specific preview with legacy launcher selection, and show coherent demo timing.
p=src/'PulseWidget.kt'
edit(p,'''val size=WidgetPolicy.size(width,options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT,160))
                val selected=if(mini)WidgetPolicy.Size.COMPACT else if(speedOnly&&size==WidgetPolicy.Size.STUDIO)WidgetPolicy.Size.MIX else size''','''val selected=WidgetPolicy.providerSize(width,options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT,160),mini,speedOnly)''')
edit(p,'State("preview","Midnight Drive","Remix Player",true,true,true,true,"Nightcore + Bass",1.35f,true,420,parts=BatteryComponents.Reading(left=91,right=82,case=43,split=true))','State("preview","Midnight Drive","Remix Player",true,true,true,true,"Nightcore + Bass",1.35f,true,420,parts=BatteryComponents.Reading(left=91,right=82,case=43,split=true),positionMs=84000L,durationMs=200000L)')
