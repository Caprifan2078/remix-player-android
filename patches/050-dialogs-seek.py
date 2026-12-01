#!/usr/bin/env python3
"""Consistent in-app dialogs and actual tap-to-seek home widget controls."""
from pathlib import Path
import sys,re,xml.etree.ElementTree as ET
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';res=root/'app/src/main/res'
def edit(path,a,b):
    s=path.read_text();assert s.count(a)==1,(path.name,a[:120],s.count(a));path.write_text(s.replace(a,b))
(res/'values'/'remix_dialogs.xml').write_text('''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="RemixDialog" parent="android:style/Theme.Material.Dialog.Alert">
        <item name="android:colorAccent">#C5B3FF</item>
        <item name="android:colorBackgroundFloating">#201C2B</item>
        <item name="android:colorBackground">#201C2B</item>
        <item name="android:textColorPrimary">#F5F1FF</item>
        <item name="android:textColorSecondary">#C4BED4</item>
        <item name="android:colorControlNormal">#C4BED4</item>
        <item name="android:colorControlActivated">#C5B3FF</item>
        <item name="android:windowLightStatusBar">false</item>
    </style>
</resources>''')
# Apply the same default to dialogs created indirectly from the application's
# themed context, including helpers that do not use MainActivity as a literal.
manifest=ET.parse(root/'app/src/main/AndroidManifest.xml').getroot()
android_ns='{http://schemas.android.com/apk/res/android}'
app=manifest.find('application')
theme=app.get(android_ns+'theme','') if app is not None else ''
if theme.startswith('@style/'):
    theme_name=theme.removeprefix('@style/')
    for file in res.glob('values*/*.xml'):
        tree=ET.parse(file)
        changed=False
        for style in tree.getroot().findall('style'):
            if style.get('name')!=theme_name:continue
            entries=[x for x in style.findall('item') if x.get('name')=='android:alertDialogTheme']
            if not entries:entries=[ET.SubElement(style,'item',name='android:alertDialogTheme')]
            entries[0].text='@style/RemixDialog';changed=True
        if changed:
            ET.register_namespace('android','http://schemas.android.com/apk/res/android')
            tree.write(file,encoding='utf-8',xml_declaration=True)
# Keep platform dialogs' input validation, choice selection and cancel semantics.
# External system-owned pickers and permission prompts are deliberately unchanged.
count=0
for p in src.glob('*.kt'):
    s=p.read_text()
    s,n=re.subn(r'(?<![\w.])((?:android\.app\.)?AlertDialog\.Builder)\((this(?:@MainActivity)?)\)',r'\1(\2,R.style.RemixDialog)',s)
    if n:p.write_text(s);count+=n
assert count==6,('expected six remaining direct platform dialogs',count)
p=src/'MainActivity.kt'
edit(p,'    private fun audioOutputSheet(){',r'''    private val outputChips=ArrayList<java.lang.ref.WeakReference<Button>>()
    private fun refreshOutputChips(){
        val text="🎧 "+HeadphoneBattery.percentLabel()
        val iter=outputChips.iterator()
        while(iter.hasNext()){
            val view=iter.next().get()
            if(view==null||!view.isAttachedToWindow)iter.remove()
            else if(view.text.toString()!=text){view.text=text;view.contentDescription="Аудиовыход и заряд · "+HeadphoneBattery.label().ifBlank{"заряд неизвестен"}}
        }
    }
    private fun audioOutputChip():Button=btn("🎧 "+HeadphoneBattery.percentLabel()){audioOutputSheet()}.apply{
        layoutParams=LinearLayout.LayoutParams(dp(72),dp(48));setPadding(0,0,0,0);setSingleLine();textSize=12f
        background=rounded(surface,12);setTextColor(accent)
        contentDescription="Аудиовыход и заряд · "+HeadphoneBattery.label().ifBlank{"заряд неизвестен"}
        addOnAttachStateChangeListener(object:View.OnAttachStateChangeListener{
            override fun onViewAttachedToWindow(v:View){outputChips.removeAll{it.get()==null||it.get()===v};outputChips.add(java.lang.ref.WeakReference(this@apply))}
            override fun onViewDetachedFromWindow(v:View){outputChips.removeAll{it.get()==null||it.get()===v}}
        })
    }
    private fun audioOutputSheet(){''')
# Preserve the old accessible description in test/automation lookup by using
# the stable base description; the button text carries the percentage.
s=p.read_text().replace('contentDescription="Аудиовыход и заряд · "+HeadphoneBattery.label().ifBlank{"заряд неизвестен"}','contentDescription="Аудиовыход и заряд"')
assert s.count('iconButton(R.drawable.remix_audio_output,"Аудиовыход и заряд"){audioOutputSheet()}')==2
s=s.replace('iconButton(R.drawable.remix_audio_output,"Аудиовыход и заряд"){audioOutputSheet()}','audioOutputChip()')
p.write_text(s)
edit(p,'if(!::transportControls.isInitialized)return','if(!::transportControls.isInitialized)return\n        refreshOutputChips()')
edit(p,'HeadphoneBattery.read(this,devices[i]){result->if(!isDestroyed)toast(result)}','HeadphoneBattery.read(this,devices[i]){result->if(!isDestroyed){refreshOutputChips();toast(result)}}')
# Replace the seek row with five direct-position targets plus an output/charge chip.
# They are real PendingIntent controls, not a fake draggable RemoteViews SeekBar.
A='http://schemas.android.com/apk/res/android'
ET.register_namespace('android',A)
def key(k):return '{'+A+'}'+k
def find(e,n):return next(x for x in e.iter() if x.get(key('id'),'').endswith('/'+n))
def setv(e,**attrs):
    for k,v in attrs.items():e.set(key(k),str(v))
points=(0,25,50,75,95)
for file in (res/'layout').glob('*pulse_widget*.xml'):
    tree=ET.parse(file);layout=tree.getroot()
    detail=find(layout,'widget_detail')
    for child in list(detail):
        if child.get(key('id'),'').endswith('/widget_quarter'):continue
        setv(child,visibility='gone')
    # The old hidden progress bar remains for compatibility with existing layouts.
    for i,point in enumerate(points):
        cell=ET.Element('TextView')
        setv(cell,id='@+id/widget_seek_'+str(i),layout_width='0dp',layout_weight='1',layout_height='36dp',layout_marginEnd='2dp',gravity='center',text='━',textSize='17sp',textColor='#5B536F',contentDescription='Перейти к '+str(point)+'% трека',background='@drawable/pulse_widget_chip')
        detail.insert(i,cell)
    out=find(layout,'widget_quarter')
    setv(out,text='🎧 —%',layout_width='56dp',textSize='11sp')
    ET.indent(layout,space='  ');tree.write(file,encoding='utf-8',xml_declaration=True)
p=src/'PulseWidget.kt'
edit(p,'                else->{\n                    val name=WidgetPolicy.selection(command,Presets.active.name)?:return','                else->{\n                    if(command.startsWith("seek")){TransportPolicy.target(command,p.currentPosition,p.duration,p.isCurrentMediaItemSeekable)?.let{p.seekTo(it)};publish(context,force=true);return}\n                    val name=WidgetPolicy.selection(command,Presets.active.name)?:return')
edit(p,'visible(R.id.widget_back10,expanded&&s.ready&&s.seekable);visible(R.id.widget_forward10,expanded&&s.ready&&s.seekable);visible(R.id.widget_progress,expanded&&s.ready&&s.seekable);visible(R.id.widget_quarter,expanded)','''visible(R.id.widget_back10,false);visible(R.id.widget_forward10,false);visible(R.id.widget_progress,false);visible(R.id.widget_quarter,expanded)
            val targets=listOf(R.id.widget_seek_0,R.id.widget_seek_1,R.id.widget_seek_2,R.id.widget_seek_3,R.id.widget_seek_4)
            val percentages=listOf(0,25,50,75,95)
            for((i,id) in targets.withIndex()){
                visible(id,expanded&&s.ready&&s.seekable)
                v.setTextColor(id,if(s.progress>=percentages[i]*10)0xffc5b3ff.toInt() else 0xff5b536f.toInt())
                v.setContentDescription(id,"Перейти к "+percentages[i]+"% трека")
                v.setOnClickPendingIntent(id,command("seek"+percentages[i]))
            }''')
edit(p,'v.setTextViewText(R.id.widget_quarter,if(s.battery.isBlank())"Выход" else s.battery.substringAfter(" · ").substringBefore(" "))','v.setTextViewText(R.id.widget_quarter,"🎧 "+(if(s.battery.isBlank())"—%" else s.battery.substringAfterLast(" · ").substringBefore(" ")))')
print("PASS: "+str(count)+" themed application dialogs, headphone percent chip, direct widget seek positions")
