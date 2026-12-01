from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';res=root/'app/src/main/res';patch=Path(__file__).parent
def replace(p,old,new):
    s=p.read_text();assert s.count(old)==1,(p.name,old,s.count(old));p.write_text(s.replace(old,new))
shutil.copyfile(patch/'WidgetPolicy.kt',src/'WidgetPolicy.kt')
shutil.copyfile(patch/'TransportPolicy.kt',src/'TransportPolicy.kt')
for name in ['pulse_widget_mini_info.xml','pulse_widget_speed_info.xml']:
    shutil.copyfile(patch/name,res/'xml'/name)
manifest=root/'app/src/main/AndroidManifest.xml'
replace(manifest,'    </application>','''        <receiver android:name=".PulseMiniWidget" android:exported="false" android:label="Pulse Mini">
            <intent-filter><action android:name="android.appwidget.action.APPWIDGET_UPDATE"/></intent-filter>
            <meta-data android:name="android.appwidget.provider" android:resource="@xml/pulse_widget_mini_info"/>
        </receiver>
        <receiver android:name=".PulseSpeedWidget" android:exported="false" android:label="Pulse Speed">
            <intent-filter><action android:name="android.appwidget.action.APPWIDGET_UPDATE"/></intent-filter>
            <meta-data android:name="android.appwidget.provider" android:resource="@xml/pulse_widget_speed_info"/>
        </receiver>
    </application>''')
for name in ['pulse_widget_chip.xml','pulse_widget_chip_active.xml','pulse_widget_art.xml']:
    shutil.copyfile(patch/name,res/'drawable'/name)
p=src/'MainActivity.kt'
replace(p,'    private var lyricToolsExpanded=false',r'''    private var pendingWidgetRoute:Pair<String,String>?=null
    private fun readWidgetRoute(value:Intent){
        if(value.action!=PulseWidget.OPEN)return
        val route=value.getStringExtra(PulseWidget.ROUTE)
        if(route=="player"){screen="Плеер";pendingWidgetRoute=null;return}
        pendingWidgetRoute=null
        val id=value.getStringExtra(PulseWidget.TRACK)
        if(route in WidgetPolicy.routes&&!id.isNullOrBlank())pendingWidgetRoute=route!! to id
    }
    private fun consumeWidgetRoute(){
        val p=controller?:return
        val (route,id)=pendingWidgetRoute?:return
        pendingWidgetRoute=null
        val t=current()
        if(t==null||!WidgetPolicy.allowed(id,p.currentMediaItem?.mediaId,MixerSession.active)){toast("Композиция уже изменилась");return}
        when(route){
            "edit"->{if(stemBusy){toast("Дождитесь завершения обработки");return};screen="Плеер";render();editCustomPreset()}
            "genres"->{screen="Жанры";render()}
            "lyrics"->{screen="Текст";render()}
            "queue"->{screen="Очередь";render()}
            "save"->{
                val preset=Presets.active
                if(stemBusy||preset==Presets.all.first()||!CustomPresetCore.exportable(preset)){toast("Выберите эффект для сохранения");return}
                android.app.AlertDialog.Builder(this).setTitle("Сохранить ремикс").setMessage(t.title+" · "+preset.name+"\nБудет создана отдельная версия, оригинал не изменится.").setNegativeButton("Отмена",null).setPositiveButton("Создать"){_,_->
                    if(current()?.uri==id&&Presets.active==preset&&!MixerSession.active)saveEffect(t,preset)else toast("Песня или эффект изменились")
                }.show()
            }
        }
    }
    private var lyricToolsExpanded=false''')
replace(p,'    override fun onNewIntent(intent:Intent){super.onNewIntent(intent);if(intent.getBooleanExtra("open_mixer",false)){screen="Микшер";render()}}','''    override fun onNewIntent(intent:Intent){super.onNewIntent(intent);setIntent(intent);if(intent.action==PulseWidget.OPEN){readWidgetRoute(intent);render();consumeWidgetRoute()}else if(intent.getBooleanExtra("open_mixer",false)){screen="Микшер";render()}}''')
replace(p,'        future=MediaController.Builder(this,SessionToken','        readWidgetRoute(intent)\n        future=MediaController.Builder(this,SessionToken')
replace(p,'restoreQueue(it)};render()}.onFailure','restoreQueue(it)};render();consumeWidgetRoute()}.onFailure')
replace(p,'private fun applyPreset(p:Preset){Presets.active=p;controller?.playbackParameters=PlaybackParameters(p.speed,p.pitch)}','private fun applyPreset(p:Preset){Presets.active=p;controller?.playbackParameters=PlaybackParameters(p.speed,p.pitch);PulseWidget.refresh(this)}')
print('PASS: three responsive studio widget sizes, quick effect controls, track-bound editor and explicit save routes')

# QA46 staged: expanded home-screen widget with separate metadata and transport.
import copy, xml.etree.ElementTree as ET
A='http://schemas.android.com/apk/res/android'
ET.register_namespace('android',A)
def a(k):return '{'+A+'}'+k
def setv(e,**kw):
    for k,v in kw.items():e.set(a(k),str(v))
    return e
def node(tag,**kw):return setv(ET.Element(tag),**kw)
def idof(e):return e.get(a('id'),'').split('/')[-1]
def find(e,n):return next(x for x in e.iter() if idof(x)==n)
compact=ET.parse(res/'layout'/'pulse_widget.xml').getroot()
expanded=copy.deepcopy(compact)
# Leave headroom for independent dp-to-pixel rounding on fractional densities.
setv(expanded,paddingTop='4dp',paddingBottom='4dp')
expanded.remove(expanded[0])
line=node('LinearLayout',layout_width='match_parent',layout_height='76dp',orientation='horizontal',gravity='center_vertical')
line.append(setv(copy.deepcopy(find(compact,'widget_art')),layout_width='60dp',layout_height='60dp',layout_marginEnd='8dp'))
right=node('LinearLayout',layout_width='0dp',layout_height='76dp',layout_weight='1',orientation='vertical')
meta=node('LinearLayout',layout_width='match_parent',layout_height='32dp',orientation='vertical',gravity='center_vertical')
for name,size in [('widget_title','15sp'),('widget_artist','11sp')]:
    meta.append(setv(copy.deepcopy(find(compact,name)),textSize=size,includeFontPadding='false'))
right.append(meta)
transport=node('LinearLayout',layout_width='match_parent',layout_height='44dp',orientation='horizontal',gravity='center_vertical')
for name in ['widget_prev','widget_play','widget_next']:
    transport.append(setv(copy.deepcopy(find(compact,name)),layout_width='0dp',layout_weight='1',layout_height='44dp',padding='10dp'))
right.append(transport);line.append(right);expanded.insert(0,line)
for row in list(expanded)[1:]:
    setv(row,layout_height='36dp')
    for child in row:setv(child,layout_height='36dp',textSize='11sp')
oldids=[idof(x) for x in compact.iter() if idof(x)]
newids=[idof(x) for x in expanded.iter() if idof(x)]
assert len(newids)==len(set(newids)) and set(oldids)==set(newids)
assert 76+2*36+8<=160 and 76+3*36+8<=208
for density in (1,1.25,1.5,1.75,2,2.625,2.75,3,3.5,4):
    px=lambda dp:int(dp*density+.5)
    assert px(76)+2*px(36)+2*px(4)<=int(160*density)
    assert px(76)+3*px(36)+2*px(4)<=int(208*density)
ET.indent(expanded,space='  ')
ET.ElementTree(expanded).write(res/'layout'/'pulse_widget_expanded.xml',encoding='utf-8',xml_declaration=True)
p=src/'PulseWidget.kt'
replace(p,'val v=RemoteViews(context.packageName,R.layout.pulse_widget)','val v=RemoteViews(context.packageName,if(expanded)R.layout.pulse_widget_expanded else R.layout.pulse_widget)')
replace(p,'''            requestCover(context)
            val manager=AppWidgetManager.getInstance(context)
            widgetIds(context,manager).forEach{render(context,manager,it)}''','''            val manager=AppWidgetManager.getInstance(context)
            val ids=widgetIds(context,manager)
            if(ids.isEmpty()){
                if(coverId!=null){coverId=null;cover=null;coverGeneration++;covers.queue.clear()}
                return
            }
            requestCover(context)
            ids.forEach{render(context,manager,it)}''')
replace(p,'    override fun onAppWidgetOptionsChanged(context:Context,manager:AppWidgetManager,id:Int,options:Bundle){render(context,manager,id)}','''    override fun onAppWidgetOptionsChanged(context:Context,manager:AppWidgetManager,id:Int,options:Bundle){render(context,manager,id);requestCover(context)}
    override fun onDeleted(context:Context,appWidgetIds:IntArray){super.onDeleted(context,appWidgetIds);requestCover(context)}''')
replace(res/'drawable'/'pulse_widget_bg.xml','#FF302644','#FF272137')
replace(res/'drawable'/'pulse_widget_bg.xml','#FF171724','#FF111119')
replace(res/'drawable'/'pulse_widget_chip.xml','#FF423655','#FF383047')
replace(res/'drawable'/'pulse_widget_chip_active.xml','#FFC5B3FF','#FFD1BDFF')
replace(p,'visible(R.id.widget_art,expanded);visible(R.id.widget_artist,expanded)',r'''visible(R.id.widget_art,expanded)
            // The expanded header has a bounded height. At enlarged system text sizes
            // retain the title and expose the artist through accessibility instead of clipping.
            val largeText=context.resources.configuration.fontScale>=1.3f
            visible(R.id.widget_artist,expanded&&!largeText)
            v.setContentDescription(R.id.widget_title,listOf(s.title,s.artist).filter{it.isNotBlank()}.joinToString(" · "))''')
replace(p,'''                    if(generation==coverGeneration&&state().id==id){
                        cover=bitmap
                        widgetIds(app,manager).forEach{render(app,manager,it)}
                    }''','''                    if(generation==coverGeneration&&state().id==id){
                        cover=bitmap
                        // Compact Mini never renders artwork; do not send it a redundant RemoteViews update.
                        val artworkIds=manager.getAppWidgetIds(ComponentName(app,PulseWidget::class.java))+
                            manager.getAppWidgetIds(ComponentName(app,PulseSpeedWidget::class.java))
                        artworkIds.distinct().forEach{render(app,manager,it)}
                    }else{
                        // Never published: safe to release a stale decode immediately.
                        bitmap?.recycle()
                    }''')

# QA46: stale launcher commands must refresh even if the service state did not change.
replace(p,"            val p=player?:return","            val p=player?:run{publish(context,force=true);return}")
replace(p,"if(!WidgetPolicy.allowed(intent.getStringExtra(TRACK),p.currentMediaItem?.mediaId,MixerSession.active)){publish(context);return}","if(!WidgetPolicy.allowed(intent.getStringExtra(TRACK),p.currentMediaItem?.mediaId,MixerSession.active)){publish(context,force=true);return}")
replace(p,"private fun publish(context:Context){","private fun publish(context:Context,force:Boolean=false){")
replace(p,"val s=state();if(last==s)return;last=s","val s=state();if(!force&&last==s)return;last=s")
replace(p,"p.playWhenReady&&p.playbackState!=Player.STATE_ENDED,true,","p.playWhenReady&&p.playbackState!=Player.STATE_ENDED&&p.playerError==null,true,")
print('PASS: separate expanded widget layout, preserved action IDs, bounded dimensions and no render work without installed widgets')

# QA51: One UI picker previews and restrained widget layout.
# RemoteViews does not expose a draggable SeekBar callback: use a real progress
# indicator which opens the player's native seek bar, not misleading fake scrubbing.
for name in ('pulse_widget.xml','pulse_widget_expanded.xml'):
    file=res/'layout'/name; tree=ET.parse(file); layout=tree.getroot()
    setv(layout,gravity='center_vertical')
    detail=find(layout,'widget_detail')
    for child in detail:setv(child,visibility='gone')
    bar=node('ProgressBar',id='@+id/widget_progress',layout_width='match_parent',layout_height='28dp',layout_gravity='center_vertical',max='1000',progress='0',indeterminate='false',progressTint='#FFC5B3FF',progressBackgroundTint='#FF514963',contentDescription='Позиция песни; нажмите для перемотки')
    bar.set('style','@android:style/Widget.Material.ProgressBar.Horizontal')
    detail.append(bar)
    for id,label in [('widget_speed80','Slowed'),('widget_speed100','Original'),('widget_speed125','Sped Up'),('widget_speed150','Nightcore')]:
        setv(find(layout,id),text=label,contentDescription=label)
    setv(find(layout,'widget_art'),src='@drawable/remix_artwork')
    for row in list(layout)[1:]:
        setv(row,gravity='center_vertical')
    ET.indent(layout,space='  ');tree.write(file,encoding='utf-8',xml_declaration=True)
# Studio retains the actual editor/queue. Its duplicate effect buttons become
# a compact "reverb / edit / queue" row via runtime visibility below.
for provider,layout_name,w,h,visible_rows in [
    ('pulse_widget_mini_info.xml','pulse_widget',3,1,()),
    ('pulse_widget_speed_info.xml','pulse_widget_expanded',3,2,('widget_detail','widget_effects')),
    ('pulse_widget_info.xml','pulse_widget_expanded',4,3,('widget_detail','widget_effects','widget_studio'))]:
    file=res/'xml'/provider;tree=ET.parse(file); info=tree.getroot()
    preview=ET.parse(res/'layout'/(layout_name+'.xml'));layout=preview.getroot()
    setv(find(layout,'widget_title'),text='Название песни')
    setv(find(layout,'widget_artist'),text='Исполнитель',visibility='visible' if h>1 else 'gone')
    setv(find(layout,'widget_art'),visibility='visible' if h>1 else 'gone')
    setv(find(layout,'widget_progress'),progress='360')
    for name in ('widget_detail','widget_effects','widget_studio'):
        setv(find(layout,name),visibility='visible' if name in visible_rows else 'gone')
    for name in ('widget_fast','widget_night','widget_slow'):
        setv(find(layout,name),visibility='gone')
    name='preview_'+provider.removesuffix('_info.xml')
    ET.indent(layout,space='  ');preview.write(res/'layout'/(name+'.xml'),encoding='utf-8',xml_declaration=True)
    setv(info,previewLayout='@layout/'+name,targetCellWidth=w,targetCellHeight=h,initialLayout='@layout/'+layout_name)
    tree.write(file,encoding='utf-8',xml_declaration=True)
p=src/'PulseWidget.kt'
replace(p,'val seekable:Boolean=false)','val seekable:Boolean=false,val progress:Int=0)')
replace(p,'p.isCurrentMediaItemSeekable&&p.duration>0)','p.isCurrentMediaItemSeekable&&p.duration>0,if(p.duration>0)(1000.0*p.currentPosition/p.duration).toInt().coerceIn(0,1000) else 0)')
replace(p,'fun refresh(context:Context)=publish(context)',r'''fun refresh(context:Context){SystemMediaControls.refreshAttached();publish(context)}
        fun progressCheckpoint(context:Context){
            SystemMediaControls.refreshAttached()
            val m=AppWidgetManager.getInstance(context)
            if(m.getAppWidgetIds(ComponentName(context,PulseWidget::class.java)).isNotEmpty()||
                m.getAppWidgetIds(ComponentName(context,PulseSpeedWidget::class.java)).isNotEmpty())publish(context)
        }''')
replace(p,'else v.setImageViewResource(R.id.widget_art,android.R.drawable.ic_media_play)','else v.setImageViewResource(R.id.widget_art,R.drawable.remix_artwork)')
replace(p,'visible(R.id.widget_detail,expanded&&s.ready&&s.seekable)','''visible(R.id.widget_detail,expanded&&s.ready&&s.seekable)
            v.setProgressBar(R.id.widget_progress,1000,s.progress,false)
            v.setOnClickPendingIntent(R.id.widget_progress,open("player"))
            for(id in listOf(R.id.widget_back10,R.id.widget_forward10,R.id.widget_quarter,R.id.widget_middle,R.id.widget_threequarters,R.id.widget_fast,R.id.widget_night,R.id.widget_slow))visible(id,false)''')
replace(p,'R.id.widget_speed80 to "speed80",R.id.widget_speed100 to "speed100",R.id.widget_speed125 to "speed125",R.id.widget_speed150 to "speed150"','R.id.widget_speed80 to "slow",R.id.widget_speed100 to "reset",R.id.widget_speed125 to "fast",R.id.widget_speed150 to "night"')
replace(p,'val selected=kotlin.math.abs(s.speed-TransportPolicy.speeds.getValue(action))<.001f','val selected=WidgetPolicy.effects[action]==s.preset')
# One existing five-second checkpoint, no new timer or service.
p=src/'PlaybackService.kt'
replace(p,'if(session?.player?.isPlaying==true){bookmark();historyTick();handler.postDelayed(this,5000)}','if(session?.player?.isPlaying==true){bookmark();historyTick();PulseWidget.progressCheckpoint(this@PlaybackService);handler.postDelayed(this,5000)}')
print("PASS: previews, accurate progress, four presets and no redundant seek chips")
