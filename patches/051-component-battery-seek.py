#!/usr/bin/env python3
"""Component battery presentation and a real draggable seek panel, using the existing session."""
from pathlib import Path
import sys,shutil,xml.etree.ElementTree as ET
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';res=root/'app/src/main/res'
def edit(path,a,b):
    s=path.read_text();assert s.count(a)==1,(path.name,a[:120],s.count(a));path.write_text(s.replace(a,b))
shutil.copyfile(Path(__file__).parent/'BatteryComponents.kt',src/'BatteryComponents.kt')
p=src/'WidgetPolicy.kt'
edit(p,'setOf("edit","save","genres","lyrics","queue")','setOf("edit","save","genres","lyrics","queue","seek")')
p=src/'MainActivity.kt'
edit(p,'            "edit"->{if(stemBusy)', '            "seek"->{showWidgetSeek(id)}\n            "edit"->{if(stemBusy)')
edit(p,'    private fun audioOutputSheet(){',r'''    private fun showWidgetSeek(expected:String){
        val p=controller?:return
        if(!WidgetPolicy.allowed(expected,p.currentMediaItem?.mediaId,MixerSession.active)){toast("Композиция изменилась");return}
        val dialog=android.app.Dialog(this)
        val panel=lyricSearchPanel()
        val track=libraryIndex.get(expected)
        panel.addView(label(track?.title?:p.mediaMetadata.title?.toString().orEmpty(),22,Color.WHITE,true))
        panel.addView(label(track?.artist?:p.mediaMetadata.artist?.toString().orEmpty(),14,muted))
        val time=label("",14,muted)
        val slider=SeekBar(this).apply{max=1000;contentDescription="Точная перемотка песни"}
        panel.addView(time);panel.addView(slider,LinearLayout.LayoutParams(-1,dp(56)))
        val controls=row()
        controls.addView(btn("Предыдущая"){if(p.hasPreviousMediaItem()){p.seekToPreviousMediaItem();dialog.dismiss()}},weight())
        val play=btn(if(p.playWhenReady)"Пауза" else "Играть"){if(p.playWhenReady)p.pause()else p.play()}
        controls.addView(play,weight())
        controls.addView(btn("Следующая"){if(p.hasNextMediaItem()){p.seekToNextMediaItem();dialog.dismiss()}},weight())
        panel.addView(controls)
        val skip=row()
        for((caption,command) in listOf("−10 сек" to "back10","+10 сек" to "forward10")){
            skip.addView(btn(caption){
                if(WidgetPolicy.allowed(expected,p.currentMediaItem?.mediaId,MixerSession.active))
                    TransportPolicy.target(command,p.currentPosition,p.duration,p.isCurrentMediaItemSeekable)?.let{p.seekTo(it)}
            },weight())
        }
        panel.addView(skip)
        val effect=label("Эффект: "+Presets.active.name,13,accent);panel.addView(effect)
        val choices=row()
        for((caption,name) in listOf("Slowed" to "Slowed + Reverb","Original" to "Оригинал","Sped Up" to "Sped Up + Bass","Nightcore" to "Nightcore + Bass")){
            choices.addView(btn(caption){
                if(WidgetPolicy.allowed(expected,p.currentMediaItem?.mediaId,MixerSession.active)){
                    Presets.all.firstOrNull{it.name==name}?.let{applyPreset(it);effect.text="Эффект: "+it.name}
                }
            }.apply{textSize=11f;setPadding(0,0,0,0)},weight())
        }
        panel.addView(choices)
        val extra=row()
        for(name in listOf("Dreamwave","Dark Bass","Club Mix")){
            extra.addView(btn(name){
                if(WidgetPolicy.allowed(expected,p.currentMediaItem?.mediaId,MixerSession.active))
                    Presets.all.firstOrNull{it.name==name}?.let{applyPreset(it);effect.text="Эффект: "+it.name}
            }.apply{textSize=11f;setPadding(0,0,0,0)},weight())
        }
        panel.addView(extra)
        panel.addView(btn("Закрыть"){dialog.dismiss()})
        var dragging=false
        fun valid()=WidgetPolicy.allowed(expected,p.currentMediaItem?.mediaId,MixerSession.active)&&p.isCurrentMediaItemSeekable&&p.duration>0
        fun position(value:Int)=p.duration.coerceAtLeast(0).let{d->d/1000*value+(d%1000)*value/1000}
        slider.setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener{
            override fun onStartTrackingTouch(bar:SeekBar){dragging=true}
            override fun onProgressChanged(bar:SeekBar,progress:Int,fromUser:Boolean){
                if(fromUser&&valid()){
                    time.text=fmt(position(progress))+" / "+fmt(p.duration)
                    if(!dragging)p.seekTo(position(progress))
                }
            }
            override fun onStopTrackingTouch(bar:SeekBar){dragging=false;if(valid())p.seekTo(position(bar.progress))}
        })
        val tick=object:Runnable{
            override fun run(){
                if(!dialog.isShowing)return
                if(!WidgetPolicy.allowed(expected,p.currentMediaItem?.mediaId,MixerSession.active)){dialog.dismiss();return}
                slider.isEnabled=valid()
                if(!dragging){
                    if(p.duration>0)slider.progress=(1000.0*p.currentPosition/p.duration).toInt().coerceIn(0,1000)
                    time.text=fmt(p.currentPosition.coerceAtLeast(0))+" / "+fmt(p.duration.coerceAtLeast(0))
                }
                play.text=if(p.playWhenReady)"Пауза" else "Играть"
                effect.text="Эффект: "+Presets.active.name
                handler.postDelayed(this,if(dragging||p.isPlaying)250L else 1000L)
            }
        }
        dialog.setOnDismissListener{handler.removeCallbacks(tick)}
        showLyricPanel(dialog,panel);handler.post(tick)
    }
    private fun audioOutputSheet(){''')
edit(p,'        val text="🎧 "+HeadphoneBattery.percentLabel()','        val parts=HeadphoneBattery.components()\n        val text=if(parts.split)parts.compact() else "🎧 "+parts.compact()')
edit(p,'            else if(view.text.toString()!=text){view.text=text;view.contentDescription="Аудиовыход и заряд"}','            else if(view.text.toString()!=text){view.text=text;view.layoutParams=view.layoutParams.apply{width=dp(if(parts.split)144 else 72)};view.contentDescription="Аудиовыход и заряд"}')
edit(p,'private fun audioOutputChip():Button=btn("🎧 "+HeadphoneBattery.percentLabel()){audioOutputSheet()}.apply{','private fun audioOutputChip():Button=btn(HeadphoneBattery.components().let{if(it.split)it.compact()else "🎧 "+it.compact()}){audioOutputSheet()}.apply{')
edit(p,'layoutParams=LinearLayout.LayoutParams(dp(72),dp(48));setPadding(0,0,0,0);setSingleLine();textSize=12f','layoutParams=LinearLayout.LayoutParams(dp(if(HeadphoneBattery.components().split)144 else 72),dp(48));setPadding(0,0,0,0);setSingleLine();textSize=12f')
# Render individual battery symbols with separate, accessible percentage labels.
A='http://schemas.android.com/apk/res/android'
ET.register_namespace('android',A)
def key(k):return '{'+A+'}'+k
def find(e,n):return next(x for x in e.iter() if x.get(key('id'),'').endswith('/'+n))
def setv(e,**attrs):
    for k,v in attrs.items():e.set(key(k),str(v))
for name,path in [('left','M7,4 H13 A4,4 0 0 1 17,8 V11 A4,4 0 0 1 13,15 H11 V21 H7 Z'),('right','M17,4 H11 A4,4 0 0 0 7,8 V11 A4,4 0 0 0 11,15 H13 V21 H17 Z'),('case','M4,9 H20 V18 A3,3 0 0 1 17,21 H7 A3,3 0 0 1 4,18 Z M4,9 V6 A2,2 0 0 1 6,4 H18 A2,2 0 0 1 20,6 V9 M10,13 H14')]:
    (res/'drawable'/('widget_battery_'+name+'.xml')).write_text(f'<vector xmlns:android="{A}" android:width="16dp" android:height="16dp" android:viewportWidth="24" android:viewportHeight="24"><path android:fillColor="#00000000" android:strokeColor="#FFC5B3FF" android:strokeWidth="1.8" android:strokeLineJoin="round" android:pathData="{path}"/></vector>')
for file in (res/'layout').glob('*pulse_widget*.xml'):
    tree=ET.parse(file);layout=tree.getroot();detail=find(layout,'widget_detail')
    for i in range(5):setv(find(layout,'widget_seek_'+str(i)),visibility='gone')
    progress=find(layout,'widget_progress')
    setv(progress,visibility='visible',layout_height='28dp',contentDescription='Открыть точную перемотку песни')
    setv(detail,layout_height='28dp')
    # Reduce nonessential padding/rows to fit component line in existing 3x2 widget.
    expanded='expanded' in file.name or 'preview' in file.name and 'mini' not in file.name
    if expanded:
        top=layout[0];setv(top,layout_height='68dp')
        right=next((x for x in top if x.tag=='LinearLayout'),None)
        if right is not None:
            setv(right,layout_height='68dp')
            if len(right)>=2:
                setv(right[0],layout_height='28dp')
                setv(right[1],layout_height='40dp')
                for item in right[1]:setv(item,layout_height='40dp')
        setv(find(layout,'widget_effects'),layout_height='28dp')
        for child in find(layout,'widget_effects'):setv(child,layout_height='28dp')
    battery=ET.Element('LinearLayout');setv(battery,id='@+id/widget_battery_parts',layout_width='match_parent',layout_height='24dp',orientation='horizontal',visibility='gone')
    for name in ('left','right','case'):
        cell=ET.SubElement(battery,'TextView')
        setv(cell,id='@+id/widget_battery_'+name,layout_width='0dp',layout_weight='1',layout_height='24dp',gravity='center',textSize='11sp',textColor='#FFE9E4FF',drawableStart='@drawable/widget_battery_'+name,drawablePadding='2dp',text='—%')
    layout.insert(list(layout).index(detail)+1,battery)
    ET.indent(layout,space='  ');tree.write(file,encoding='utf-8',xml_declaration=True)
p=src/'PulseWidget.kt'
edit(p,'val battery:String="")','val battery:String="",val parts:BatteryComponents.Reading=BatteryComponents.Reading())')
edit(p,'.copy(battery=HeadphoneBattery.label())','.copy(battery=HeadphoneBattery.label(),parts=HeadphoneBattery.components())')
edit(p,'visible(R.id.widget_progress,false);visible(R.id.widget_quarter,expanded)','visible(R.id.widget_progress,expanded&&s.ready&&s.seekable);visible(R.id.widget_quarter,expanded&&!s.parts.split)\n            v.setContentDescription(R.id.widget_progress,"Открыть точную перемотку песни")\n            v.setOnClickPendingIntent(R.id.widget_progress,open("seek"))')
edit(p,'visible(id,expanded&&s.ready&&s.seekable)','visible(id,false)')
edit(p,'            v.setTextViewText(R.id.widget_quarter,"🎧 "+(if(s.battery.isBlank())"—%" else s.battery.substringAfterLast(" · ").substringBefore(" ")))','''            v.setTextViewText(R.id.widget_quarter,"🎧 "+BatteryComponents.format(s.parts.single))
            visible(R.id.widget_battery_parts,expanded&&s.parts.split)
            for((id,title,percent) in listOf(Triple(R.id.widget_battery_left,"Левый наушник",s.parts.left),Triple(R.id.widget_battery_right,"Правый наушник",s.parts.right),Triple(R.id.widget_battery_case,"Кейс",s.parts.case))){
                v.setTextViewText(id,BatteryComponents.format(percent))
                v.setContentDescription(id,title+" · "+BatteryComponents.format(percent))
                v.setOnClickPendingIntent(id,open("output"))
            }''')
edit(p,'        private fun build(context:Context,s:State,size:WidgetPolicy.Size,compactTransport:Boolean=true):RemoteViews{','''        internal fun testComponentView(context:Context):RemoteViews=build(context,State("qa-track","QA Track","QA Artist",true,true,true,true,"Nightcore + Bass",1.35f,true,parts=BatteryComponents.Reading(left=91,right=82,case=43,split=true)),WidgetPolicy.Size.STUDIO)
        private fun build(context:Context,s:State,size:WidgetPolicy.Size,compactTransport:Boolean=true):RemoteViews{''')
print("PASS: named battery components and native draggable seek panel with live playback effects")
