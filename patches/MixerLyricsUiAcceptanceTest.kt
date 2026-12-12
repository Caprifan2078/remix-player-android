package app.remix.player

import android.content.ComponentName
import android.content.Intent
import android.os.SystemClock
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import android.widget.Button
import android.widget.SeekBar
import android.text.Spanned
import android.text.style.UnderlineSpan
import androidx.core.content.FileProvider
import androidx.media3.common.MediaItem
import androidx.media3.common.util.UnstableApi
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import org.junit.Test
import org.junit.Assert.*
import org.junit.runner.RunWith
import java.io.File
import java.io.FileInputStream
import java.util.concurrent.TimeUnit
import kotlin.math.sin

/** Tests actual Android view state on the main looper, not stale uiautomator XML.
 * Synthetic audio only; CI runs on a disposable emulator. */
@RunWith(AndroidJUnit4::class)
@UnstableApi
class MixerLyricsUiAcceptanceTest {
    private val inst=InstrumentationRegistry.getInstrumentation()
    private val c=inst.targetContext
    private fun main(block:()->Unit)=inst.runOnMainSync{block()}
    private fun await(message:String,timeout:Long=15000,condition:()->Boolean){
        val end=SystemClock.elapsedRealtime()+timeout
        while(SystemClock.elapsedRealtime()<end){var ok=false;main{ok=condition()};if(ok)return;SystemClock.sleep(80)}
        fail(message)
    }
    private fun shell(command:String):String=inst.uiAutomation.executeShellCommand(command).use{fd->
        FileInputStream(fd.fileDescriptor).bufferedReader().use{it.readText()}
    }
    private fun activity():MainActivity?=ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).filterIsInstance<MainActivity>().lastOrNull()
    private fun views(v:View):Sequence<View> = sequence {
        yield(v);if(v is ViewGroup)for(i in 0 until v.childCount)yieldAll(views(v.getChildAt(i)))
    }
    private fun texts():List<TextView> = activity()?.window?.decorView?.let{views(it).filterIsInstance<TextView>().toList()}.orEmpty()
    private fun button(text:String):Button?=texts().filterIsInstance<Button>().firstOrNull{it.text.toString()==text&&it.isShown&&it.isEnabled}
    private fun matchesDescription(value:CharSequence?,expected:String):Boolean{
        return value==expected||(expected=="Открыть экран воспроизведения"&&value?.toString()?.startsWith(expected+": ")==true)
    }
    private fun click(text:String){
        main{if(button(text)==null&&text in listOf("Музыка","Версии","Студия","Текст","Онлайн","Настройки и память")){
            val menu=activity()?.window?.decorView?.let{views(it).firstOrNull{v->v.isShown&&v.contentDescription=="Меню навигации"}}
            if(menu!=null)assertTrue(menu.performClick())
        }}
        await("Missing enabled UI button: "+text){button(text)!=null};main{assertTrue(button(text)!!.performClick())}
    }
    private fun capture(name:String){inst.waitForIdleSync();SystemClock.sleep(450);val bitmap=inst.uiAutomation.takeScreenshot()?:error("Screenshot unavailable");try{File(c.filesDir,"qa-"+name+".png").outputStream().use{assertTrue(bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG,100,it))}}finally{bitmap.recycle()}}
    private fun fixture(twoTracks:Boolean=false,plainLyrics:Boolean=false,extraSongs:Int=0,artistAliases:Boolean=false,customLyrics:String?=null,block:(MediaController)->Unit){
        val uid=java.util.UUID.randomUUID().toString()
        val dir=File(File(c.filesDir,"stems").apply{mkdirs()},uid).apply{check(mkdirs())}
        val wav=File(File(c.filesDir,"mixes").apply{mkdirs()},"qa-ui-"+uid+".wav")
        val frames=44100L*30
        val uri=FileProvider.getUriForFile(c,"app.remix.player.files",wav)
        val second=File(wav.parentFile,"qa-ui-second-"+uid+".wav")
        val secondUri=FileProvider.getUriForFile(c,"app.remix.player.files",second)
        val lib=c.getSharedPreferences("library",0);val old=lib.getString("tracks",null)
        val cache=c.getSharedPreferences("stem_cache",0)
        val mixer=c.getSharedPreferences("mixer",0);val asked=mixer.contains("asked_notifications");val oldAsked=mixer.getBoolean("asked_notifications",false)
        val lyricsUi=c.getSharedPreferences("lyrics_ui",0);val follow=lyricsUi.contains("follow");val oldFollow=lyricsUi.getBoolean("follow",true)
        var future:com.google.common.util.concurrent.ListenableFuture<MediaController>?=null
        var controller:MediaController?=null
        var launched:MainActivity?=null
        try {
            val data=java.nio.ByteBuffer.allocate(44100*4).order(java.nio.ByteOrder.LITTLE_ENDIAN)
            repeat(44100){i->val v=(sin(2*Math.PI*i*220/44100)*900).toInt().toShort();data.putShort(v);data.putShort(v)}
            repeat(4){i->File(dir,"$i.pcm").outputStream().buffered().use{w->repeat(30){w.write(data.array())}}}
            File(dir,"meta").writeText("$frames\n4\n")
            wav.outputStream().buffered().use{w->StemCore.header(w,frames);repeat(30){w.write(data.array())}}
            val song=org.json.JSONObject().put("uri",uri.toString()).put("group",uri.toString()).put("title","QA UI synthetic").put("artist",if(artistAliases)"badCurt" else "QA")
                .put("lyrics",customLyrics?:if(plainLyrics)"Первое второе третье\nСледующая строка" else "[00:01.000]<00:01.000>Первое <00:02.000>второе <00:03.000>третье\n[00:08.000]Следующая строка")
            val arr=org.json.JSONArray(old?:"[]").put(song)
            if(twoTracks){wav.copyTo(second);arr.put(org.json.JSONObject().put("uri",secondUri.toString()).put("group",secondUri.toString()).put("title","QA second song").put("artist",if(artistAliases)"Bad Curt" else "QA"))}
            if(artistAliases){
                for((i,artist) in listOf("Bad Curt","Бэд Кёрт","Queen","Queens").withIndex()){
                    val id="content://app.remix.player.files/qa-artist-"+uid+"-"+i
                    arr.put(org.json.JSONObject().put("uri",id).put("group",id).put("title","QA Alias "+i).put("artist",artist))
                }
            }
            repeat(extraSongs){i->val id="content://app.remix.player.files/qa-list-"+uid+"-"+i;arr.put(org.json.JSONObject().put("uri",id).put("group",id).put("title",String.format(java.util.Locale.ROOT,"QA Continuous %03d",i)).put("artist","QA"))}
            check(lib.edit().putString("tracks",arr.toString()).commit())
            check(cache.edit().putString(uri.toString(),uid).commit())
            check(mixer.edit().putBoolean("asked_notifications",true).commit())
            check(lyricsUi.edit().putBoolean("follow",true).commit())
            main{future=MediaController.Builder(c.applicationContext,SessionToken(c.applicationContext,ComponentName(c,PlaybackService::class.java))).buildAsync()}
            val p=future!!.get(15,TimeUnit.SECONDS);controller=p
            val item=MediaItem.Builder().setMediaId(uri.toString()).setUri(uri).setRequestMetadata(MediaItem.RequestMetadata.Builder().setMediaUri(uri).build()).build()
            main{MixerSession.stop(c);p.pause();p.setMediaItems(if(twoTracks)listOf(item,item.buildUpon().setMediaId(secondUri.toString()).setUri(secondUri).setRequestMetadata(MediaItem.RequestMetadata.Builder().setMediaUri(secondUri).build()).build())else listOf(item));p.prepare()}
            await("Fixture queue not loaded"){p.currentMediaItem?.mediaId==uri.toString()&&p.duration in 29900L..30100L}
            launched=inst.startActivitySync(Intent(c,MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("open_mixer",true)) as MainActivity
            await("Mixer screen not ready"){button("▶ Слушать микс")!=null}
            block(p)
        } finally {
            // Keep the external controller bound until the Activity releases its
            // own future. Android 10 otherwise can tear down the old ServiceRecord
            // while ActivityServiceConnectionsHolder still owns a connection.
            var destroyed=false
            try{
                val closing=mutableSetOf<MainActivity>()
                main{MixerSession.stop(c);controller?.let{it.pause();it.clearMediaItems()}
                    launched?.let{closing.add(it)}
                    for(stage in listOf(Stage.CREATED,Stage.STARTED,Stage.RESUMED,Stage.PAUSED,Stage.STOPPED)){
                        closing.addAll(ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(stage).filterIsInstance<MainActivity>())
                    }
                    closing.filterNot{it.isDestroyed}.forEach{it.finish()}
                }
                await("Previous activity did not finish before controller teardown"){closing.all{it.isDestroyed}}
                destroyed=true
            }finally{
                main{future?.let{MediaController.releaseFuture(it)}}
                inst.waitForIdleSync()
            }
            lib.edit().apply{if(old==null)remove("tracks")else putString("tracks",old)}.commit()
            cache.edit().remove(uri.toString()).commit()
            mixer.edit().apply{if(asked)putBoolean("asked_notifications",oldAsked)else remove("asked_notifications")}.commit()
            lyricsUi.edit().apply{if(follow)putBoolean("follow",oldFollow)else remove("follow")}.commit()
            wav.delete();second.delete();dir.deleteRecursively()
            assertTrue("Activity lifecycle teardown did not complete",destroyed)
        }
    }
    @Test fun repeatedActivityAndServiceLifecyclePreservesQueue(){
        repeat(2){
            fixture{p->
                await("Fixture media item unavailable after rebind"){p.mediaItemCount==1&&p.duration>0}
                lateinit var old:MainActivity
                main{old=activity()?:error("Activity missing");old.recreate()}
                await("Activity did not recreate with its controller"){old.isDestroyed&&activity()?.let{it!==old}==true&&button("▶ Слушать микс")!=null}
                await("External controller lost playback queue during recreation"){p.mediaItemCount==1&&p.duration>0}
                // Finish the recreated instance as well; fixture owns the initial one.
                lateinit var fresh:MainActivity
                main{fresh=activity()?:error("Recreated activity missing");fresh.finish()}
                await("Recreated activity did not finish"){fresh.isDestroyed}
            }
        }
    }
    @Test fun continuousLibraryContainsAll300Songs(){
        fixture(extraSongs=300){
            click("Музыка")
            fun list()=activity()?.window?.decorView?.let{views(it).filterIsInstance<android.widget.ListView>().firstOrNull{v->v.isShown&&v.contentDescription=="Список песен"}}
            await("Expected one native continuous list with >300 rows"){(list()?.adapter?.count?:0)>=301}
            main{
                val l=list()!!
                assertTrue("List should recycle rows instead of constructing 300 views",l.childCount<60)
                assertFalse("Native overlay must not intercept row menus",l.isFastScrollEnabled)
                val rail=views(activity()!!.window.decorView).filterIsInstance<LibraryScrollRail>().single{it.isShown}
                val lr=android.graphics.Rect();val rr=android.graphics.Rect()
                assertTrue(l.getGlobalVisibleRect(lr));assertTrue(rail.getGlobalVisibleRect(rr))
                assertTrue("Scroll rail must be outside list hit surface",rr.left>=lr.right)
                assertTrue("Rail must have a nonempty touch surface",rr.width()>0&&rr.height()>0)
                val density=c.resources.displayMetrics.density
                fun dp(n:Int)=(n*density).toInt()
                assertFalse("Fast scroll permanently consumes visual space",l.isFastScrollAlwaysVisible)
                assertEquals(View.SCROLLBARS_INSIDE_OVERLAY,l.scrollBarStyle)
                assertTrue("Oversized empty space on right",l.paddingRight<=1)
                val row=l.getChildAt(0)
                val action=views(row).first{it.contentDescription=="Действия с песней"}
                val rowRect=android.graphics.Rect();val listRect=android.graphics.Rect()
                assertTrue(action.getGlobalVisibleRect(rowRect));assertTrue(l.getGlobalVisibleRect(listRect))
                assertTrue("Menu must retain 48dp touch target",rowRect.width()>=dp(48)-1)
                assertTrue("Trailing menu too far from list edge",listRect.right-rowRect.right<=dp(30)+2)
                assertTrue("Rows must fill library width",row.width>=l.width-dp(26)-2)
                if(c.resources.configuration.fontScale<=1.15f)assertTrue("Track row excessive height",row.height<=dp(88))
                assertFalse(texts().any{it.text.toString().contains("Перейти на страницу")})
            }
            // Drag/tap the actual separate rail to reach the final row.
            lateinit var railRect:android.graphics.Rect
            main{railRect=android.graphics.Rect();assertTrue(views(activity()!!.window.decorView).filterIsInstance<LibraryScrollRail>().single{it.isShown}.getGlobalVisibleRect(railRect))}
            shell("input tap "+railRect.centerX()+" "+(railRect.bottom-2))
            await("The last song must be accessible without page buttons"){texts().any{it.isShown&&it.text.toString()=="QA Continuous 299"}}
            capture("library-continuous-end")
            // Actual pointer input on long-library trailing menu, not performClick.
            lateinit var menuRect:android.graphics.Rect
            main{
                val l=list()!!;val row=(0 until l.childCount).map{l.getChildAt(it)}.first{v->views(v).filterIsInstance<TextView>().any{it.text.toString()=="QA Continuous 299"}}
                menuRect=android.graphics.Rect();assertTrue(views(row).first{it.contentDescription=="Действия с песней"}.getGlobalVisibleRect(menuRect))
                assertTrue(menuRect.height()>=((48*c.resources.displayMetrics.density).toInt()-1))
            }
            shell("input tap "+menuRect.centerX()+" "+menuRect.centerY())
            val deadline=SystemClock.elapsedRealtime()+5000;var opened=false
            while(SystemClock.elapsedRealtime()<deadline&&!opened){
                val w=inst.uiAutomation.rootInActiveWindow
                opened=w?.findAccessibilityNodeInfosByText("QA Continuous 299")?.any{it.text?.toString()=="QA Continuous 299"&&it.isVisibleToUser}==true&&w.findAccessibilityNodeInfosByText("Играть следующей…").any{it.isVisibleToUser}
                if(!opened)SystemClock.sleep(100)
            }
            capture(if(opened)"library-long-row-menu" else "library-long-row-menu-failed")
            if(!opened){
                val root=inst.uiAutomation.rootInActiveWindow
                val labels=mutableListOf<String>()
                fun collect(n:android.view.accessibility.AccessibilityNodeInfo?,depth:Int=0){if(n==null||depth>8||labels.size>100)return;n.text?.let{labels.add(it.toString())};for(i in 0 until n.childCount)collect(n.getChild(i),depth+1)}
                collect(root);println("QA menu tap bounds=$menuRect labels=$labels")
            }
            assertTrue("Long-list menu did not open after real tap",opened)
            shell("input keyevent 4")
            click("Сортировка")
            clickSheetText("Последние добавленные")
            await("Newest-added sort should place the last imported row first"){list()?.firstVisiblePosition==0&&texts().any{it.isShown&&it.text.toString()=="QA Continuous 299"}}
            capture("library-continuous-sort")
        }
    }
    @Test fun automaticArtistPlaylistAndActiveRowFollowActualPlayer(){
        fixture(twoTracks=true,artistAliases=true){p->
            click("Музыка")
            fun list()=activity()?.window?.decorView?.let{views(it).filterIsInstance<android.widget.ListView>().firstOrNull{v->v.isShown&&v.contentDescription=="Список песен"}}
            fun activeTitle():String?{
                val l=list()?:return null
                for(i in 0 until l.childCount){
                    val row=l.getChildAt(i)
                    if(row.isActivated)return views(row).filterIsInstance<TextView>().firstOrNull{it.text.toString().startsWith("QA ")}?.text?.toString()
                }
                return null
            }
            click("Плейлисты")
            clickSheetText("По исполнителям")
            clickSheetText("Bad Curt · 4")
            await("Artist aliases should share one actual playlist"){list()?.adapter?.count==4}
            await("Current track is not marked in artist playlist"){activeTitle()=="QA UI synthetic"}
            capture("artist-playlist-active")
            main{p.seekTo(1,0)}
            await("Active row did not follow track change"){activeTitle()=="QA second song"}
            main{
                val l=list()!!
                assertFalse("Short artist playlist must not reserve a fast-scroll touch zone",l.isFastScrollEnabled)
                val active=(0 until l.childCount).map{l.getChildAt(it)}.first{it.isActivated}
                val action=views(active).first{it.contentDescription=="Действия с песней"}
                val rect=android.graphics.Rect()
                assertTrue(action.getGlobalVisibleRect(rect))
                assertTrue("Song menu must have a usable touch target",rect.width()>=((48*c.resources.displayMetrics.density).toInt()-1))
            }
            lateinit var rect:android.graphics.Rect
            main{
                val l=list()!!
                val active=(0 until l.childCount).map{l.getChildAt(it)}.first{it.isActivated}
                rect=android.graphics.Rect()
                views(active).first{it.contentDescription=="Действия с песней"}.getGlobalVisibleRect(rect)
            }
            shell("input tap "+rect.centerX()+" "+rect.centerY())
            val end=SystemClock.elapsedRealtime()+5000
            var opened=false
            while(SystemClock.elapsedRealtime()<end&&!opened){
                val window=inst.uiAutomation.rootInActiveWindow
                opened=window?.findAccessibilityNodeInfosByText("QA second song")?.any{it.text?.toString()=="QA second song"&&it.isVisibleToUser}==true &&
                    window.findAccessibilityNodeInfosByText("Играть следующей…")?.any{it.text?.toString()=="Играть следующей…"&&it.isVisibleToUser}==true
                if(!opened)SystemClock.sleep(100)
            }
            assertTrue("Actual tap on trailing menu did not open the song dialog",opened)
            capture("artist-playlist-song-menu")
            shell("input keyevent 4")
            main{val input=views(activity()!!.window.decorView).filterIsInstance<android.widget.EditText>().first{it.isShown&&it.contentDescription=="Поиск по песне, исполнителю, альбому или ремиксу"};input.setText("badcurt")}
            await("Alias search lost tracks inside automatic playlist"){list()?.adapter?.count==4}
        }
    }
    @Test fun everyPresetHasAUsefulDescription(){
        fixture{
            main{
                val a=activity()?:error("Missing activity")
                val method=a.javaClass.getDeclaredMethod("presetDescription",Preset::class.java).apply{isAccessible=true}
                val all=Presets.all.map{p->p to (method.invoke(a,p) as String)}
                assertEquals(50,all.size)
                assertTrue(all.all{it.second.isNotBlank()})
                assertTrue(all.first{it.first.name=="Nightcore"}.second.contains("выше тон"))
                assertTrue(all.first{it.first.name=="Deep Bass"}.second.contains("бас"))
                assertTrue(all.first{it.first.name=="Slowed + Reverb"}.second.contains("реверберация"))
                assertTrue(all.first{it.first.name=="Оригинал"}.second.contains("Исходный звук"))
            }
        }
    }
    @Test fun onlineRecognitionExtractsBoundedMonoClipAndParsesResult(){
        fixture{p->
            var id="";main{id=p.currentMediaItem!!.mediaId}
            val valid=LocalAudioInspection.inspect(c,android.net.Uri.parse(id))
            assertEquals(AudioSourceCheck.Access.READY,valid.access)
            assertTrue("Real fixture container must have an audio track",valid.inspected&&valid.audioMime?.startsWith("audio/")==true)
            val root=File(c.filesDir,"mixes")
            val empty=File.createTempFile("qa-empty-",".mp3",root)
            val broken=File.createTempFile("qa-broken-",".mp3",root)
            try{
                broken.writeText("not an audio stream")
                val emptyUri=FileProvider.getUriForFile(c,"app.remix.player.files",empty)
                val brokenUri=FileProvider.getUriForFile(c,"app.remix.player.files",broken)
                assertEquals(AudioSourceCheck.Access.EMPTY,LocalAudioInspection.inspect(c,emptyUri).access)
                val malformed=LocalAudioInspection.inspect(c,brokenUri)
                assertEquals(AudioSourceCheck.Access.READY,malformed.access)
                assertNull(malformed.audioMime)
                assertTrue(empty.delete())
                assertEquals(AudioSourceCheck.Access.UNAVAILABLE,LocalAudioInspection.inspect(c,emptyUri).access)
                assertEquals("not an audio stream",broken.readText())
            }finally{empty.delete();broken.delete()}
            val clip=OnlineAudioRecognition.extractClip(c,android.net.Uri.parse(id),5000L)
            val h=java.nio.ByteBuffer.wrap(clip).order(java.nio.ByteOrder.LITTLE_ENDIAN)
            assertEquals("RIFF",String(clip,0,4,Charsets.US_ASCII))
            assertEquals(clip.size-8,h.getInt(4))
            assertEquals(1,h.getShort(22).toInt())
            assertEquals(44100,h.getInt(24))
            assertEquals(16,h.getShort(34).toInt())
            assertEquals(44100*10*2,h.getInt(40))
            assertEquals(44+44100*10*2,clip.size)
            // Scan the existing primitive bytes. ByteArray.drop boxes into a
            // List<Byte> and allocates >3.5 MB for this 10-second test clip.
            assertTrue("PCM payload must contain sound",(44 until clip.size).any{i->clip[i].toInt()!=0})
            val hit=OnlineAudioRecognition.parse("""{"status":"success","result":{"title":"Адская колыбельная","artist":"Пошлая Молли","album":"QA","timecode":"00:20"}}""")
            assertEquals("Адская колыбельная",hit?.title);assertEquals("Пошлая Молли",hit?.artist)
            assertNull(OnlineAudioRecognition.parse("""{"status":"success","result":null}"""))
            assertTrue(runCatching{OnlineAudioRecognition.parse("""{"status":"error","error":{"error_code":901}}""")}.isFailure)
            assertFalse(OnlineAudioRecognition.validToken("bad\r\nheader"))
            assertTrue(OnlineAudioRecognition.validToken("example_token-123"))
            main{assertEquals(id,p.currentMediaItem?.mediaId);assertFalse(p.playWhenReady)}
        }
    }
    @Test fun portalWidgetShowsRealSeekAndOutputControls(){
        main{
            val holder=android.widget.FrameLayout(c)
            val root=PulseWidget.testView(c,280,208).apply(c,holder)
            val lyrics=root.findViewById<TextView>(R.id.widget_lyrics)
            assertEquals("Текст",lyrics.text.toString())
            assertEquals(View.VISIBLE,lyrics.visibility)
            assertTrue(lyrics.hasOnClickListeners())
            val queue=root.findViewById<TextView>(R.id.widget_queue)
            val effect=root.findViewById<TextView>(R.id.widget_edit)
            assertEquals("Очередь",queue.text.toString())
            assertEquals("Эффект",effect.text.toString())
            val footer=lyrics.parent as android.view.ViewGroup
            assertSame(footer,queue.parent);assertSame(footer,effect.parent)
            assertTrue(footer.indexOfChild(lyrics)<footer.indexOfChild(queue))
            assertTrue(footer.indexOfChild(queue)<footer.indexOfChild(effect))
            for(shortcut in listOf(lyrics,queue,effect)){
                assertEquals(View.VISIBLE,shortcut.visibility)
                assertTrue(shortcut.hasOnClickListeners())
                assertTrue(shortcut.background is android.graphics.drawable.RippleDrawable)
            }
            val back=root.findViewById<View>(R.id.widget_back10)
            val next=root.findViewById<View>(R.id.widget_forward10)
            val output=root.findViewById<TextView>(R.id.widget_quarter)
            val progress=root.findViewById<View>(R.id.widget_progress)
            assertEquals(View.VISIBLE,back.visibility)
            assertEquals(View.VISIBLE,next.visibility)
            assertTrue(back.hasOnClickListeners())
            assertTrue(next.hasOnClickListeners())
            assertEquals("Назад на 10 секунд",back.contentDescription.toString())
            assertEquals("Вперёд на 10 секунд",next.contentDescription.toString())
            assertEquals(View.VISIBLE,progress.visibility)
            assertTrue(progress.hasOnClickListeners())
            assertEquals("Открыть точную перемотку песни",progress.contentDescription.toString())
            val exact=root.findViewById<View>(R.id.widget_seek_exact)
            assertEquals(View.VISIBLE,exact.visibility)
            assertTrue(exact.hasOnClickListeners())
            val taps=intArrayOf(R.id.widget_tap_0,R.id.widget_tap_1,R.id.widget_tap_2,R.id.widget_tap_3,R.id.widget_tap_4,R.id.widget_tap_5,R.id.widget_tap_6,R.id.widget_tap_7,R.id.widget_tap_8,R.id.widget_tap_9,R.id.widget_tap_10)
            for((i,id) in taps.withIndex()){
                val tap=root.findViewById<View>(id)
                assertEquals(View.VISIBLE,tap.visibility)
                assertTrue(tap.hasOnClickListeners())
                assertEquals("Перейти к "+(i*10)+"% трека",tap.contentDescription.toString())
            }
            assertEquals(View.VISIBLE,output.visibility)
            assertEquals("—%",output.text.toString())
            assertNotNull(output.compoundDrawablesRelative[0])
            val ids=listOf(R.id.widget_seek_0,R.id.widget_seek_1,R.id.widget_seek_2,R.id.widget_seek_3,R.id.widget_seek_4)
            for((i,id) in ids.withIndex()){
                val target=root.findViewById<View>(id)
                assertEquals(View.GONE,target.visibility)
                assertEquals("Перейти к "+listOf(0,25,50,75,95)[i]+"% трека",target.contentDescription.toString())
                assertTrue(target.hasOnClickListeners())
            }
            assertEquals("Аудиовыход и заряд",output.contentDescription.toString())
            assertEquals("QA Artist · Nightcore + Bass",root.findViewById<TextView>(R.id.widget_artist).text.toString())
        }
        main{
            val holder=android.widget.FrameLayout(c)
            val root=PulseWidget.testComponentView(c).apply(c,holder)
            assertEquals(View.GONE,root.findViewById<View>(R.id.widget_quarter).visibility)
            assertEquals(View.VISIBLE,root.findViewById<View>(R.id.widget_battery_parts).visibility)
            for((id,value) in listOf(R.id.widget_battery_left to "91%",R.id.widget_battery_right to "82%",R.id.widget_battery_case to "43%")){
                val item=root.findViewById<TextView>(id)
                assertEquals(value,item.text.toString())
                assertNotNull(item.compoundDrawablesRelative[0])
                assertTrue(item.hasOnClickListeners())
            }
        }
        assertEquals("—%",HeadphoneBattery.percentLabel())
        for(percent in 0..100){
            assertEquals(2000L*percent,TransportPolicy.target("seek"+percent,1000,200000,true))
            assertNull(TransportPolicy.target("seek"+percent,1000,200000,false))
        }
        assertEquals(Long.MAX_VALUE,TransportPolicy.target("seek100",0,Long.MAX_VALUE,true))
        for(bad in listOf("seek-1","seek101","seek00","seek999","seek"))assertNull(TransportPolicy.target(bad,0,200000,true))
        assertEquals(0,HeadphoneBattery.percent(byteArrayOf(0)))
        assertEquals(100,HeadphoneBattery.percent(byteArrayOf(100)))
        assertNull(HeadphoneBattery.percent(byteArrayOf(101)))
        assertNull(HeadphoneBattery.percent(byteArrayOf(-1)))
        assertNull(HeadphoneBattery.percent(byteArrayOf()))
        assertNull(HeadphoneBattery.percent(byteArrayOf(50,60)))
    }
    @Test fun widgetSeekPanelKeepsPlaybackAndEffects(){
        fixture{p->
            val old=Presets.active
            try{
                main{
                    val a=activity()?:error("Missing activity")
                    val id=p.currentMediaItem!!.mediaId
                    p.play()
                    a.javaClass.getDeclaredMethod("showWidgetSeek",String::class.java).apply{isAccessible=true}.invoke(a,id)
                }
                val deadline=SystemClock.elapsedRealtime()+8000
                var slider:android.view.accessibility.AccessibilityNodeInfo?=null
                while(SystemClock.elapsedRealtime()<deadline){
                    slider=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText("Точная перемотка песни")?.firstOrNull{node->node.isVisibleToUser&&node.className?.toString()=="android.widget.SeekBar"}
                    if(slider!=null)break
                    SystemClock.sleep(100)
                }
                assertNotNull("Real seek slider visible in widget panel",slider)
                val args=android.os.Bundle().apply{putFloat(android.view.accessibility.AccessibilityNodeInfo.ACTION_ARGUMENT_PROGRESS_VALUE,500f)}
                assertTrue(slider!!.performAction(android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction.ACTION_SET_PROGRESS.id,args))
                await("Seek should move the active track to the middle"){p.currentPosition in 14000L..22000L&&p.playWhenReady}
                clickSheetText("Nightcore")
                await("Effect applied while playback remains active"){p.playWhenReady&&kotlin.math.abs(p.playbackParameters.speed-1.35f)<.01f}
                capture("widget-exact-seek-panel")
                shell("input keyevent 4")
                await("Dismissal should not pause playback"){p.playWhenReady}
            }finally{main{p.pause();Presets.active=old;p.playbackParameters=androidx.media3.common.PlaybackParameters(old.speed,old.pitch)}}
        }
    }
    @Test fun onlinePortalAndAudioOutputEntryPoints(){
        fixture{
            click("Онлайн")
            click("Музыкальный портал")
            fun visible(value:String)=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText(value)?.any{it.isVisibleToUser}==true
            var end=SystemClock.elapsedRealtime()+5000
            while(SystemClock.elapsedRealtime()<end&&!visible("Музыкальный портал"))SystemClock.sleep(100)
            assertTrue(visible("Музыкальный портал"))
            assertTrue(visible("Bandcamp"))
            shell("input keyevent 4")
            main{
                val a=activity()?:error("Missing activity")
                val button=views(a.window.decorView).firstOrNull{it.isShown&&it.contentDescription=="Аудиовыход и заряд"}?:error("Missing audio output")
                assertTrue(button.performClick())
            }
            end=SystemClock.elapsedRealtime()+5000
            while(SystemClock.elapsedRealtime()<end&&!visible("Проверить заряд наушников"))SystemClock.sleep(100)
            assertTrue(visible("Проверить заряд наушников"))
            assertTrue(visible("Выбрать устройство воспроизведения"))
            shell("input keyevent 4")
        }
    }
    @Test fun licensedCatalogSeparatesStreamFromDownloadPermission(){
        val json="""{"headers":{"status":"success"},"results":[{"id":"100","name":"Allowed","artist_name":"QA","album_name":"QA","audio":"https://prod-1.storage.jamendo.com/?trackid=100","audiodownload":"https://prod-1.storage.jamendo.com/download/track/100/mp32/","audiodownload_allowed":true,"releasedate":"2026-01-03","duration":180},{"id":"101","name":"Stream only","artist_name":"QA","audio":"https://prod-1.storage.jamendo.com/?trackid=101","audiodownload":"https://prod-1.storage.jamendo.com/download/track/101/mp32/","audiodownload_allowed":false},{"id":"102","name":"Wrong origin","artist_name":"QA","audio":"https://example.org/a","audiodownload":"https://jamendo.com.example.org/download","audiodownload_allowed":true}]}"""
        val entries=JamendoCatalog.parse(json)
        assertEquals(3,entries.size)
        assertNotNull(entries[0].audio);assertNotNull(entries[0].download)
        assertEquals("2026-01-03",entries[0].date)
        assertNotNull(entries[1].audio);assertNull(entries[1].download)
        assertNull(entries[2].audio);assertNull(entries[2].download)
        val audio="""{"query":{"pages":[{"pageid":123,"title":"File:QA music.ogg","imageinfo":[{"mime":"audio/ogg","url":"https://upload.wikimedia.org/wikipedia/commons/a/a0/QA_music.ogg","size":10000,"extmetadata":{"LicenseShortName":{"value":"CC BY 4.0"},"Artist":{"value":"<b>QA</b>"}}}]},{"pageid":456,"title":"File:Unknown license.ogg","imageinfo":[{"mime":"audio/ogg","url":"https://upload.wikimedia.org/wikipedia/commons/a/a0/b.ogg","size":10000,"extmetadata":{"LicenseShortName":{"value":"All rights reserved"}}}]}]}}"""
        val commons=FreeAudioCatalog.parse(audio)
        assertEquals(1,commons.size);assertEquals("QA",commons.single().artist);assertEquals("CC BY 4.0",commons.single().license)
        assertEquals("https://commons.wikimedia.org/?curid=123",commons.single().page)
        val audius="""{"data":{"id":"ABC","title":"QA track","user":{"name":"QA"},"is_streamable":true,"is_downloadable":false,"access":{"stream":true,"download":false}}}"""
        val track=AudiusCatalog.parse(audius).single()
        assertTrue(track.streamable);assertFalse(track.downloadable);assertNotNull(AudiusCatalog.streamUrl(track))
        assertTrue(runCatching{AudiusCatalog.downloadUrl(track)}.isFailure)
    }
    @Test fun onlineStoreParsesVersionsAndRejectsNonStoreUrls(){
        val raw="""{"results":[{"kind":"song","trackId":123,"trackName":"Paparazzi","artistName":"Lady Gaga","trackTimeMillis":208000,"releaseDate":"2008-08-19T00:00:00Z","collectionName":"The Fame","trackViewUrl":"https://music.apple.com/us/song/paparazzi/123"},{"kind":"song","trackId":456,"trackName":"Paparazzi (demo)","artistName":"Lady Gaga","trackTimeMillis":209000,"releaseDate":"2006-01-01","trackViewUrl":"https://itunes.apple.com/us/album/demo/456"},{"kind":"song","trackId":789,"trackName":"Fake","artistName":"QA","trackViewUrl":"https://music.apple.com.evil.example/fake"}]}"""
        val entries=StoreCatalog.parseSearch(raw)
        assertEquals(2,entries.size)
        assertEquals("2008-08-19",entries.first().date)
        assertEquals("Paparazzi (demo)",entries.last().title)
        assertEquals(209000L,entries.last().ms)
        val feed="""{"feed":{"results":[{"id":"123","name":"Paparazzi","artistName":"Lady Gaga","url":"https://music.apple.com/us/song/paparazzi/123","releaseDate":"2008-08-19"},{"id":"456","name":"Fake","artistName":"QA","url":"http://music.apple.com/us/song/fake/456"}]}}"""
        assertEquals(1,StoreCatalog.parseChart(feed).size)
        assertEquals(0L,StoreCatalog.parseChart(feed).first().ms)
        val recording="""{"recordings":[{"id":"01234567-89ab-cdef-0123-456789abcdef","title":"Paparazzi","artist-credit":[{"name":"Lady Gaga"}],"first-release-date":"2006","disambiguation":"demo","length":209000,"isrcs":["USABC0600001","bad-code"],"releases":[{"title":"Demo release"}]}]}"""
        val mb=RecordingCatalog.parse(recording).single()
        assertEquals("demo",mb.edition)
        assertEquals("2006",mb.date)
        assertEquals(setOf("USABC0600001"),mb.isrcs)
        assertTrue(RecordingCatalog.editionQuery("Paparazzi demo 2006").contains("firstreleasedate:2006*"))
    }
    @Test fun onlineDiscoveryShowsSeparateVersionsAndDownloadableFilter(){
        fixture{
            click("Онлайн")
            main{
                val a=activity()?:error("No activity")
                fun field(name:String,value:Any){a.javaClass.getDeclaredField(name).apply{isAccessible=true}.set(a,value)}
                field("onlineMode","search")
                field("onlineSubmitted","Lady Gaga Paparazzi")
                field("onlineRecordings",listOf(
                    RecordingCatalog.Song("01234567-89ab-cdef-0123-456789abcdef","Paparazzi","Lady Gaga",210000,"2008"),
                    RecordingCatalog.Song("01234567-89ab-cdef-0123-456789abcdee","Paparazzi (demo)","Lady Gaga",209000,"2006","Demo")
                ))
                field("onlineStore",listOf(StoreCatalog.Song("123","Paparazzi (live)","Lady Gaga",180000,"2022","Live","https://music.apple.com/us/song/paparazzi/123")))
                field("onlineRows",listOf(AudiusCatalog.Song("QA123","QA independent track","QA","Test",120,true,true,"2026")))
                a.javaClass.getDeclaredMethod("renderOnlineResults").apply{isAccessible=true}.invoke(a)
            }
            await("Default online screen keeps recording metadata visible"){
                val labels=texts().map{it.text.toString()}
                "QA independent track" in labels&&"Paparazzi (demo)" in labels&&"Послушать" in labels&&"Скачать" in labels
            }
            capture("online-all-first")
            click("Только доступное аудио")
            await("Playable-only filter excludes metadata without an audio source"){
                val labels=texts().map{it.text.toString()}
                "QA independent track" in labels&&"Paparazzi (demo)" !in labels
            }
            capture("online-playable-first")
            click("Показать сведения обо всех версиях")
            await("Distinct versions are not merged or hidden"){
                val labels=texts().map{it.text.toString()}
                "Paparazzi" in labels&&"Paparazzi (demo)" in labels&&"Paparazzi (live)" in labels&&"QA independent track" in labels
            }
            capture("online-multisource-results")
            click("Можно скачать · 1")
            await("Only source-permitted download remains"){
                val labels=texts().map{it.text.toString()}
                "QA independent track" in labels&&"Paparazzi (demo)" !in labels&&"Paparazzi (live)" !in labels
            }
            capture("online-download-filter")
            click("Все записи")
            await("Removing filter must restore all versions"){texts().any{it.text.toString()=="Paparazzi (demo)"}}
        }
    }
    @Test fun musicBrainzRecordingResponseKeepsCyrillicIdentity(){
        val raw="""{"recordings":[{"id":"01234567-89ab-cdef-0123-456789abcdef","title":"Адская колыбельная","length":179000,"artist-credit":[{"name":"Пошлая Молли"}]},{"id":"not-an-id","title":"Fake","artist-credit":[{"name":"QA"}]}]}"""
        val result=RecordingCatalog.parse(raw)
        assertEquals(1,result.size)
        assertEquals("Адская колыбельная",result.single().title)
        assertEquals("Пошлая Молли",result.single().artist)
        assertEquals(179000L,result.single().ms)
        val q=RecordingCatalog.query("Адская колыбельная Пошлая Молли")
        assertEquals("(recording:\"Адская\" OR artist:\"Адская\") AND (recording:\"колыбельная\" OR artist:\"колыбельная\") AND (recording:\"Пошлая\" OR artist:\"Пошлая\") AND (recording:\"Молли\" OR artist:\"Молли\")",q)
        assertEquals("(recording:\"a\\:b\" OR artist:\"a\\:b\")",RecordingCatalog.query("a:b"))
    }
    @Test fun mixerActualButtonsBackgroundResumeAndPause(){
        fixture {
            click("▶ Слушать микс")
            await("Click did not start the actual audio track"){MixerSession.active&&MixerSession.position()>44100&&button("Ⅱ Пауза микса")!=null}
            main{
                val all=texts().filterIsInstance<Button>()
                val solo=all.firstOrNull{it.contentDescription=="Только Ударные"}?:error("Solo control not found")
                val mute=all.firstOrNull{it.contentDescription=="Включить или выключить Ударные"}?:error("Mute control not found")
                val slider=activity()?.window?.decorView?.let{views(it).filterIsInstance<SeekBar>().firstOrNull{v->v.contentDescription=="Громкость: Ударные"}}?:error("Track slider not found")
                assertEquals("Соло",solo.text.toString())
                assertEquals("Выключить",mute.text.toString())
                assertNotSame("Track actions must not share the slider row",slider.parent,solo.parent)
                assertSame(solo.parent,mute.parent)
                val sliderPos=IntArray(2);val actionPos=IntArray(2)
                slider.getLocationOnScreen(sliderPos);solo.getLocationOnScreen(actionPos)
                assertTrue("Track actions must sit below the slider",actionPos[1]>=sliderPos[1]+slider.height)
                val minHeight=(48*c.resources.displayMetrics.density).toInt()
                assertTrue("Solo target below 48dp",solo.height>=minHeight)
                assertTrue("Mute target below 48dp",mute.height>=minHeight)
                assertTrue(solo.performClick())
            }
            await("Solo did not change live gains"){MixerSession.request?.gains?.contentEquals(floatArrayOf(1f,0f,0f,0f))==true}
            var before=0L;main{before=MixerSession.position()}
            shell("input keyevent 3")
            await("Activity did not leave foreground"){activity()==null}
            await("Mixer not progressing in background"){MixerSession.active&&MixerSession.position()>before+44100*3}
            assertTrue("Foreground mixer service missing",shell("dumpsys activity services app.remix.player/.MixerService").contains("isForeground=true"))
            shell("am start -W --activity-single-top -n app.remix.player/.MainActivity --ez open_mixer true")
            await("Mixer UI did not reflect running session"){MixerSession.active&&button("Ⅱ Пауза микса")!=null&&texts().any{Regex("Микшер · 0:(0[5-9]|[1-2][0-9])").matches(it.text.toString())}}
            capture("mixer-resumed")
            click("Ⅱ Пауза микса")
            await("Pause did not stop mixer"){!MixerSession.active&&button("▶ Слушать микс")!=null}
            val deadline=SystemClock.elapsedRealtime()+5000
            while(SystemClock.elapsedRealtime()<deadline&&shell("dumpsys activity services app.remix.player/.MixerService").contains("isForeground=true"))SystemClock.sleep(100)
            assertFalse("Service still foreground after pause",shell("dumpsys activity services app.remix.player/.MixerService").contains("isForeground=true"))
            main{assertTrue((MixerSession.bookmark?.frame?:0)>44100*3)}
            capture("mixer-paused")
        }
    }
    private fun clickSheetText(text:String){
        val end=SystemClock.elapsedRealtime()+8000
        while(SystemClock.elapsedRealtime()<end){
            val root=inst.uiAutomation.rootInActiveWindow
            val node=root?.findAccessibilityNodeInfosByText(text)?.firstOrNull{it.text?.toString()==text&&it.isClickable&&it.isVisibleToUser}
            if(node!=null&&node.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK))return
            SystemClock.sleep(100)
        }
        fail("Sheet action unavailable: "+text)
    }
    @Test fun systemMediaCommandsChangeSpeedAndEffectWithoutChangingQueue(){
        fixture(twoTracks=true){p->
            val original=Presets.active
            var speed=1f
            var pitch=1f
            try{
                main{
                    p.pause()
                    speed=p.playbackParameters.speed;pitch=p.playbackParameters.pitch
                    Presets.active=Presets.all.first()
                    p.playbackParameters=androidx.media3.common.PlaybackParameters(1f,1f)
                }
                fun send(action:String){
                    var result:com.google.common.util.concurrent.ListenableFuture<androidx.media3.session.SessionResult>?=null
                    main{
                        val command=androidx.media3.session.SessionCommand(action,android.os.Bundle.EMPTY)
                        assertTrue("Session command not advertised: "+action,p.availableSessionCommands.contains(command))
                        result=p.sendCustomCommand(command,android.os.Bundle.EMPTY)
                    }
                    assertEquals(androidx.media3.session.SessionResult.RESULT_SUCCESS,result!!.get(5,TimeUnit.SECONDS).resultCode)
                }
                main{
                    val labels=SystemMediaControls.buttons(1f,"Оригинал").map{it.displayName.toString()}
                    assertTrue(labels[0].contains("1× → 1.25×"))
                    assertTrue(labels[1].contains("Оригинал → Sped Up"))
                    val after=SystemMediaControls.buttons(1.25f,"Sped Up")
                    assertTrue(after[0].displayName.toString().contains("1.25× → 1.5×"))
                    assertTrue(after[1].displayName.toString().contains("Sped Up → Nightcore"))
                    assertNotEquals(SystemMediaControls.buttons(1f,"Оригинал")[0].iconResId,after[0].iconResId)
                }
                click("Музыка")
                main{
                    val open=views(activity()!!.window.decorView).first{it.isShown&&matchesDescription(it.contentDescription,"Открыть экран воспроизведения")}
                    assertTrue(open.performClick())
                }
                await("Expanded player must show the live effect label"){texts().any{it.isShown&&it.contentDescription=="Текущий эффект"&&it.text.toString()=="Оригинал"}}
                send(SystemMediaControls.SPEED)
                await("System speed did not reach playback engine"){p.playbackParameters.speed==1.25f}
                main{assertEquals(0,p.currentMediaItemIndex);assertFalse(p.playWhenReady)}
                send(SystemMediaControls.EFFECT)
                await("System effect did not reach playback engine"){Presets.active.name=="Оригинал"&&p.playbackParameters.speed==1f}
                send(SystemMediaControls.EFFECT)
                await("Sped Up did not reach playback engine"){Presets.active.name=="Sped Up"&&p.playbackParameters.speed==Presets.active.speed}
                await("Notification effect did not reach visible player"){texts().any{it.isShown&&it.contentDescription=="Текущий эффект"&&it.text.toString()=="Sped Up"}}
                main{assertEquals(0,p.currentMediaItemIndex);assertFalse(p.playWhenReady)}
            }finally{main{Presets.active=original;p.playbackParameters=androidx.media3.common.PlaybackParameters(speed,pitch)}}
        }
    }
    @Test fun dedicatedSettingsPagesAndMiniPlayerAreReachable(){
        fixture(twoTracks=true){p->
            click("Музыка")
            fun shown()=activity()?.window?.decorView?.let{views(it).filter{v->v.isShown}.toList()}.orEmpty()
            fun control(desc:String)=shown().firstOrNull{matchesDescription(it.contentDescription,desc)}
            await("Missing mini-player controls"){control("Обложка текущей песни")!=null&&control("Перемотка мини-плеера") is android.widget.SeekBar&&control("Предыдущая композиция")!=null}
            main{assertNull(control("Настройки"))}
            main{assertTrue(control("Меню навигации")!!.performClick())}
            await("Settings entry missing"){button("Настройки и память")!=null}
            main{button("Настройки и память")!!.performClick()}
            await("Import/export entry missing"){control("Импорт и экспорт")!=null}
            main{control("Импорт и экспорт")!!.performClick()}
            await("Import/export is not a separate screen"){control("Назад к настройкам")!=null&&button("Создать резервную копию ZIP")!=null&&control("Модели и нейросети")==null}
            main{control("Назад к настройкам")!!.performClick()}
            await("Settings page not restored"){control("Модели и нейросети")!=null}
            main{control("Модели и нейросети")!!.performClick()}
            await("Models page missing"){control("Назад к настройкам")!=null&&shown().filterIsInstance<android.widget.TextView>().any{it.text.toString().startsWith("Распознавание текста песни")}}
            shell("input keyevent 4")
            await("Back did not restore settings"){control("Импорт и экспорт")!=null}
            main{assertEquals(0,p.currentMediaItemIndex);assertFalse(p.playWhenReady)}
            capture("device-feedback-settings")
        }
    }
    @Test fun drawerRoutesCloseOverlayAndKeepLibraryReachable(){
        fixture(twoTracks=true){p->
            click("Музыка")
            fun control(desc:String)=activity()?.window?.decorView?.let{views(it).firstOrNull{v->v.isShown&&matchesDescription(v.contentDescription,desc)}}
            fun open(){
                await("Navigation shortcut unavailable"){control("Меню навигации")!=null}
                main{assertTrue(control("Меню навигации")!!.performClick())}
                await("Drawer did not open"){control("Закрыть меню")!=null}
            }
            fun selected():String? {
                val a=activity()?:return null
                return a.javaClass.getDeclaredField("screen").apply{isAccessible=true}.get(a) as? String
            }
            open()
            await("Appearance destinations missing"){button("Оформление приложения")!=null&&button("Оформление виджетов")!=null}
            main{
                val app=button("Оформление приложения")!!
                val widget=button("Оформление виджетов")!!
                assertNotNull(app.compoundDrawables[0]);assertNotNull(widget.compoundDrawables[0])
                val min=(48*app.resources.displayMetrics.density).toInt()
                assertTrue("Appearance touch target too short",app.height>=min&&widget.height>=min)
            }
            capture("drawer-appearance-icons")
            main{assertTrue(control("Закрыть меню")!!.performClick())}
            await("Drawer failed to close"){control("Закрыть меню")==null}
            for((entry,screen) in listOf("Версии" to "Версии","Студия" to "Студия","Текст" to "Текст","Онлайн" to "Загрузки","Настройки и память" to "Настройки","История" to "История")){
                open()
                await("Missing drawer entry: "+entry){button(entry)!=null}
                main{assertTrue(button(entry)!!.performClick())}
                await("Wrong destination or drawer remained open: "+entry){selected()==screen&&control("Закрыть меню")==null}
                open()
                main{assertTrue(button("Музыка")!!.performClick())}
                await("Cannot return to library from: "+entry){selected()=="Музыка"&&control("Закрыть меню")==null&&control("Открыть экран воспроизведения")!=null}
            }
            open()
            main{assertTrue(control("Закрыть меню")!!.performClick())}
            await("Close changed screen"){selected()=="Музыка"&&control("Закрыть меню")==null}
            open()
            shell("input keyevent 4")
            await("Back failed to close drawer"){selected()=="Музыка"&&control("Закрыть меню")==null}
            main{assertEquals(0,p.currentMediaItemIndex);assertFalse("Navigation started playback",p.playWhenReady)}
            capture("drawer-library-after-routes")
        }
    }
    @Test fun appearanceThemePersistsAcrossRecreationWithoutChangingQueue(){
        val prefs=c.getSharedPreferences("appearance",0)
        val old=prefs.getString("theme",null)
        try{
            check(prefs.edit().putString("theme","graphite").commit())
            fixture { p->
                click("Музыка")
                var mediaId="";main{mediaId=p.currentMediaItem!!.mediaId;p.seekTo(2400)}
                lateinit var menu:MainActivity
                main{
                    menu=activity()?:error("No activity")
                    assertTrue(views(menu.window.decorView).first{it.isShown&&it.contentDescription=="Меню навигации"}.performClick())
                }
                click("Оформление приложения")
                capture("themes-chooser")
                clickSheetText("Выбрать: Океан")
                await("Theme selection or activity recreation failed"){activity()!=null&&activity()!==menu&&prefs.getString("theme",null)=="ocean"}
                await("Theme recreation lost track"){p.currentMediaItem?.mediaId==mediaId&&p.currentPosition in 1800..3200}
                await("Recreated theme header and transport not laid out"){
                    val a=activity()
                    a!=null&&a!==menu&&a.window.decorView.let{root->
                        views(root).any{it.isShown&&it.width>0&&it.height>0&&it.contentDescription=="Меню навигации"}&&
                        views(root).any{it.isShown&&it.width>0&&it.height>0&&it.contentDescription=="Перемотка мини-плеера"}
                    }
                }
                main{
                    assertFalse("Changing appearance started playback",p.playWhenReady)
                    val a=activity()?:error("Recreated activity missing")
                    val content=a.findViewById<android.view.ViewGroup>(android.R.id.content)
                    val host=content.getChildAt(0) as android.view.ViewGroup
                    val root=host.getChildAt(0)
                    val expected=AppPalette.find("ocean").bg
                    // Target SDK 35 enforces transparent system bars on Android 15.
                    // Inspect the actual surface under the system bars, not a deprecated property.
                    val background=root.background as? android.graphics.drawable.ColorDrawable
                    assertNotNull("Theme root must have an explicit palette background",background)
                    assertEquals("Visible theme background did not update",expected,background!!.color)
                    if(android.os.Build.VERSION.SDK_INT<35)assertEquals(expected,a.window.statusBarColor)
                    if(android.os.Build.VERSION.SDK_INT>=35){
                        val insets=root.rootWindowInsets?.getInsets(android.view.WindowInsets.Type.systemBars() or android.view.WindowInsets.Type.displayCutout())
                        assertNotNull("Edge-to-edge insets were not dispatched",insets)
                        val decor=a.window.decorView
                        val origin=IntArray(2);decor.getLocationOnScreen(origin)
                        val header=views(root).first{it.isShown&&it.contentDescription=="Меню навигации"}
                        val transport=views(root).first{it.isShown&&it.contentDescription=="Перемотка мини-плеера"}
                        val top=IntArray(2);val bottom=IntArray(2)
                        header.getLocationOnScreen(top);transport.getLocationOnScreen(bottom)
                        assertTrue("Header overlaps status bar",top[1]>=origin[1]+insets!!.top)
                        assertTrue("Transport overlaps navigation bar",bottom[1]+transport.height<=origin[1]+decor.height-insets.bottom)
                    }
                }
                click("Текст");capture("theme-ocean-karaoke")
                click("На весь экран")
                await("Focus mode did not hide the global header"){button("Свернуть")!=null&&activity()?.window?.decorView?.let{views(it).none{v->v.isShown&&v.contentDescription=="Меню навигации"}}==true}
                main{assertEquals(mediaId,p.currentMediaItem?.mediaId);assertFalse(p.playWhenReady)}
                capture("theme-ocean-focus")
                click("Свернуть")
                await("Could not exit focus mode"){button("На весь экран")!=null}
            }
        }finally{prefs.edit().apply{if(old==null)remove("theme")else putString("theme",old)}.commit()}
    }
    @Test fun miniPlayerTouchTargetsAreAtLeast48Dp(){
        fixture { p->
            click("Музыка")
            fun control(desc:String)=activity()?.window?.decorView?.let{views(it).firstOrNull{v->v.isShown&&matchesDescription(v.contentDescription,desc)}}
            await("Mini-player controls missing"){control("Обложка текущей песни")!=null&&control("Перемотка мини-плеера")!=null&&control("Предыдущая композиция")!=null&&control("Открыть экран воспроизведения")!=null}
            main{
                val density=activity()!!.resources.displayMetrics.density
                val min=(48*density).toInt()
                val cover=control("Обложка текущей песни")!!
                val seek=control("Перемотка мини-плеера")!!
                val previous=control("Предыдущая композиция")!!
                val next=control("Следующая композиция")?:error("Missing next track action")
                val title=control("Открыть экран воспроизведения")!!
                assertTrue("Mini cover touch target below 48dp: ${cover.width}x${cover.height}",cover.width>=min&&cover.height>=min)
                assertTrue("Mini seek target below 48dp: ${seek.width}x${seek.height}",seek.height>=min)
                assertTrue("Previous target below 48dp: ${previous.width}x${previous.height}",previous.width>=min&&previous.height>=min)
                assertTrue("Next target below 48dp",next.width>=min&&next.height>=min)
                val config=activity()!!.resources.configuration
                val split=config.screenWidthDp<350||(config.fontScale>1.25f&&config.screenWidthDp<420)
                if(split){
                    assertSame("Previous belongs beside timeline",seek.parent,previous.parent)
                    assertSame("Next belongs beside timeline",seek.parent,next.parent)
                    assertNotSame("Metadata must not compete with skip buttons",title.parent,previous.parent)
                    if(config.screenWidthDp>=300){
                        assertTrue("Metadata too narrow: ${title.width/density}dp",title.width>=128*density)
                        assertTrue("Seek too narrow: ${seek.width/density}dp",seek.width>=100*density)
                    }
                }else{assertSame(title.parent,previous.parent);assertSame(title.parent,next.parent)}
                assertTrue("Metadata target below 48dp: ${title.width}x${title.height}",title.width>=min&&title.height>=min)
                val metadata=title as? ViewGroup ?: error("Title and artist must share one target")
                assertTrue(metadata.isClickable)
                assertTrue("Track title must be announced",metadata.contentDescription.toString().contains("QA UI synthetic"))
                assertEquals(2,metadata.childCount)
                val titleText=metadata.getChildAt(0) as android.widget.TextView
                assertEquals(2,titleText.maxLines)
                if(config.screenWidthDp>=300&&config.fontScale<=1.15f){
                    val layout=titleText.layout?:error("Metadata not laid out")
                    assertTrue("Short test title unexpectedly truncated",(0 until layout.lineCount).none{layout.getEllipsisCount(it)>0})
                }
                assertTrue("Duplicate tiny metadata action",(0 until metadata.childCount).none{metadata.getChildAt(it).isClickable})
                val row=cover.parent as? ViewGroup ?: error("Mini-player row is not a ViewGroup")
                assertTrue("Mini-player row below 48dp",row.height>=min)
            }
            main{assertEquals(0,p.currentMediaItemIndex);assertFalse(p.playWhenReady)}
        }
    }
    @Test fun primaryPlayerControlsWorkThroughRealTouches(){
        fixture(twoTracks=true){p->
            click("Музыка")
            fun control(desc:String)=activity()?.window?.decorView?.let{views(it).firstOrNull{v->v.isShown&&v.isClickable&&matchesDescription(v.contentDescription,desc)}}
            fun tap(desc:String){
                val rect=android.graphics.Rect()
                await("Missing visible touch target $desc"){val v=control(desc);v!=null&&v.getGlobalVisibleRect(rect)&&rect.height()>=((48*c.resources.displayMetrics.density).toInt()-1)}
                shell("input tap "+rect.centerX()+" "+rect.centerY())
            }
            tap("Открыть экран воспроизведения")
            tap("Воспроизвести");await("Play did not start"){p.isPlaying&&p.currentPosition>250}
            tap("Следующая композиция");await("Next did not advance"){p.currentMediaItemIndex==1&&p.isPlaying}
            tap("Предыдущая композиция");await("Previous did not return"){p.currentMediaItemIndex==0&&p.isPlaying}
            tap("Пауза");await("Pause did not stop"){!p.playWhenReady&&!p.isPlaying}
            tap("Назад к музыке");await("Mini-player lost after return"){control("Открыть экран воспроизведения")!=null}
            tap("Открыть экран воспроизведения");await("Duplicate full transport after reentry"){views(activity()!!.window.decorView).filterIsInstance<WaveSeekBar>().count{it.isShown}==1}
            capture("primary-player-controls")
        }
    }
    @Test fun compactLibraryAndExpandedPlayerHaveOneTitleAndVisibleSeek(){
        fixture { p->
            click("Музыка")
            fun shown()=activity()?.window?.decorView?.let{views(it).filter{v->v.isShown}.toList()}.orEmpty()
            fun control(desc:String)=shown().firstOrNull{matchesDescription(it.contentDescription,desc)&&it.isClickable}
            fun waveKey():String?{val a=activity()?:return null;return a.javaClass.getDeclaredField("waveKey").apply{isAccessible=true}.get(a) as? String}
            await("Library mini-player missing"){control("Открыть экран воспроизведения")!=null}
            main{assertNull("Hidden waveform must not decode in library",waveKey())}
            main{
                assertNull("Full transport must not be visible on library",shown().filterIsInstance<WaveSeekBar>().firstOrNull())
                assertTrue("Library action wall is still visible",texts().none{it.isShown&&it.text.toString() in listOf("Инструменты библиотеки…","Темп / скорость…","Добавить найденные песни в очередь…")})
                assertNotNull(control("Фильтры и инструменты"));assertNotNull(control("Меню навигации"));assertNull("Old bottom studio navigation still visible",button("Студия"))
            }
            capture("compact-library")
            main{assertTrue(control("Открыть экран воспроизведения")!!.performClick())}
            await("Expanded player missing visible timeline"){
                val wave=shown().filterIsInstance<WaveSeekBar>().singleOrNull()
                val rect=android.graphics.Rect()
                wave!=null&&wave.getGlobalVisibleRect(rect)&&rect.height()>=((48*c.resources.displayMetrics.density).toInt()-1)&&rect.width()>100
            }
            main{
                assertEquals("Expanded track title repeated",1,texts().count{it.isShown&&it.text.toString()=="QA UI synthetic"})
                assertNull("Mini-player remains visible in full player",control("Открыть экран воспроизведения"))
                for(desc in listOf("В избранное","Версии композиции","Ещё","Очередь","Текст песни","Случайный порядок воспроизведения","Предыдущая композиция","Следующая композиция","Режим повтора")){
                    val v=control(desc)?:error("Missing action: "+desc)
                    val min=(48*c.resources.displayMetrics.density).toInt()-1
                    assertTrue("Touch target too small: "+desc,v.width>=min&&v.height>=min)
                }
                val wave=shown().filterIsInstance<WaveSeekBar>().single()
                val bmp=android.graphics.Bitmap.createBitmap(wave.width,wave.height,android.graphics.Bitmap.Config.ARGB_8888)
                try{
                    wave.draw(android.graphics.Canvas(bmp))
                    val y=(wave.paddingTop+wave.height-wave.paddingBottom)/2
                    assertTrue("No visible timeline pixels",(wave.paddingLeft until wave.width-wave.paddingRight).any{x->bmp.getPixel(x,y)==0xff70677e.toInt()||bmp.getPixel(x,y)==0xffc0b0ff.toInt()||bmp.getPixel(x,y)==0xffe8dfff.toInt()})
                }finally{bmp.recycle()}
            }
            await("Visible player did not request waveform"){waveKey()!=null}
            // A shown view can still be entirely below the scroll viewport.
            // Verify the actual hit rectangles before taking the player screenshot.
            await("Player shortcuts clipped by artwork on compact screen"){
                val min=(48*c.resources.displayMetrics.density).toInt()-1
                listOf("Текст песни","Версии композиции","Эффекты").all{desc->
                    val v=control(desc);val rect=android.graphics.Rect()
                    v!=null&&v.getGlobalVisibleRect(rect)&&rect.width()>=min&&rect.height()>=min
                }
            }
            // Capture before the strict bounds assertions, so a failed run still has visual evidence.
            capture("expanded-player")
            main{
                val meta=texts().single{it.isShown&&it.contentDescription=="Текущий эффект"};val shortcut=control("Текст песни")!!
                val timeline=shown().filterIsInstance<WaveSeekBar>().single();val transport=control("Воспроизвести")!!
                val m=android.graphics.Rect();val a=android.graphics.Rect();val t=android.graphics.Rect();val b=android.graphics.Rect()
                assertTrue(meta.getGlobalVisibleRect(m));assertTrue(shortcut.getGlobalVisibleRect(a));assertTrue(timeline.getGlobalVisibleRect(t));assertTrue(transport.getGlobalVisibleRect(b))
                assertTrue("Keep familiar shortcuts between song information and timeline",m.bottom<=a.top&&a.bottom<=t.top)
                assertTrue("Timeline must remain above primary transport",t.bottom<=b.top)
                assertTrue("Gap after shortcuts too large",t.top-a.bottom<=((36*c.resources.displayMetrics.density).toInt()+2))
                assertTrue("Primary transport clipped",b.height()>=((48*c.resources.displayMetrics.density).toInt()-1))
                val viewport=android.graphics.Rect();assertTrue(activity()!!.window.decorView.getGlobalVisibleRect(viewport))
                assertTrue("Primary control still too close to navigation bar: play=$b viewport=$viewport",b.centerY()<viewport.top+(viewport.height()*.86f).toInt())
            }
            main{
                for(desc in listOf("Случайный порядок воспроизведения","Предыдущая композиция","Следующая композиция","Режим повтора")){
                    val v=control(desc) as? Button?:error("Transport control missing: "+desc)
                    assertTrue("Transport must use vector foreground: "+desc,v.foreground is android.graphics.drawable.LayerDrawable)
                }
                assertTrue(control("Эффекты")!!.performClick())
            }
            clickSheetText("Все эффекты")
            val until=SystemClock.elapsedRealtime()+8000
            var catalog=false
            while(SystemClock.elapsedRealtime()<until&&!catalog){
                catalog=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText("Все эффекты")?.any{it.text?.toString()=="Все эффекты"}==true
                if(!catalog)SystemClock.sleep(100)
            }
            assertTrue("Full effect catalog not visible",catalog)
            capture("effects-catalog")
            val input=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText("Поиск ремикса")?.firstOrNull{it.isEditable}
                ?:error("Effect search field unavailable")
            val args=android.os.Bundle().apply{putCharSequence(android.view.accessibility.AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,"dreamwave")}
            assertTrue(input.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SET_TEXT,args))
            val searchUntil=SystemClock.elapsedRealtime()+5000
            var filtered=false
            while(SystemClock.elapsedRealtime()<searchUntil&&!filtered){
                val root=inst.uiAutomation.rootInActiveWindow
                filtered=root?.findAccessibilityNodeInfosByText("Dreamwave")?.any{it.isVisibleToUser&&it.isClickable}==true &&
                    root.findAccessibilityNodeInfosByText("Результатов: 1").any{it.isVisibleToUser}
                if(!filtered)SystemClock.sleep(100)
            }
            assertTrue("Remix catalog search did not filter to one result",filtered)
            capture("effects-search")
            shell("input keyevent 4")
            await("Effect catalog navigated away from playback"){control("Текст песни")!=null&&control("Очередь")!=null}
            main{assertTrue(control("Текст песни")!!.performClick())}
            await("Lyrics screen lacks synchronized content"){texts().any{it.isShown&&it.text.toString().startsWith("Первое второе третье")}}
            capture("lyrics-clean")
        }
    }
    @Test fun quickEffectSelectionKeepsPlayerAndGroupedSettings(){
        fixture(twoTracks=true){p->
            val old=Presets.active
            try{
                click("Музыка")
                fun control(desc:String)=activity()?.window?.decorView?.let{views(it).firstOrNull{v->v.isShown&&matchesDescription(v.contentDescription,desc)}}
                await("Mini-player missing"){control("Открыть экран воспроизведения")!=null}
                main{assertTrue(control("Открыть экран воспроизведения")!!.performClick())}
                await("Effects action missing"){control("Эффекты")!=null}
                var cover:View?=null
                main{cover=control("Обложка композиции");p.pause();assertTrue(control("Эффекты")!!.performClick())}
                clickSheetText(if(old.name=="Sped Up")"Оригинал" else "Sped Up")
                val target=if(old.name=="Sped Up")"Оригинал" else "Sped Up"
                await("Quick preset not applied",2000){Presets.active.name==target&&p.playbackParameters.speed==Presets.active.speed}
                main{assertSame("Applying preset rebuilt artwork",cover,control("Обложка композиции"));assertEquals(0,p.currentMediaItemIndex);assertFalse(p.playWhenReady)}
                main{assertTrue(control("Назад к музыке")!!.performClick())}
                await("Library navigation menu missing"){control("Меню навигации")!=null}
                main{assertTrue(control("Меню навигации")!!.performClick())}
                click("Настройки и память")
                await("Settings groups not shown"){control("Модели и нейросети")!=null&&control("Импорт и экспорт")!=null&&control("Хранилище и кеш")!=null}
                main{assertTrue(texts().none{it.isShown&&it.text.toString().startsWith("Whisper · установить")})}
                capture("settings-grouped")
                main{assertTrue(control("Модели и нейросети")!!.performClick())}
                await("Models group did not open"){control("Назад к настройкам")!=null&&texts().any{it.isShown&&it.text.toString()=="Нейросети на устройстве"}&&texts().any{it.isShown&&it.text.toString()=="Модели и нейросети"}}
                capture("settings-models")
            }finally{main{Presets.active=old;p.playbackParameters=androidx.media3.common.PlaybackParameters(old.speed,old.pitch)}}
        }
    }
    @Test fun artworkSwipeBothDirectionsAndTransitionDiscovery(){
        fixture(twoTracks=true){p->
            click("Музыка")
            fun control(desc:String)=activity()?.window?.decorView?.let{views(it).firstOrNull{v->v.isShown&&matchesDescription(v.contentDescription,desc)}}
            await("Drawer did not close after navigation"){control("Открыть экран воспроизведения")!=null&&control("Закрыть меню")==null}
            main{assertTrue(control("Открыть экран воспроизведения")!!.performClick())}
            await("Player artwork missing"){control("Обложка композиции")?.width?.let{it>100}==true}
            fun swipe(direction:Int,vertical:Boolean=false){
                val rect=android.graphics.Rect()
                main{assertTrue(control("Обложка композиции")!!.getGlobalVisibleRect(rect))}
                val x=rect.centerX();val y=rect.centerY();val d=rect.width()/3
                if(vertical)shell("input swipe $x ${y-d} $x ${y+d} 300")
                else shell("input swipe ${x-direction*d} $y ${x+direction*d} $y 300")
            }
            main{assertEquals(0,p.currentMediaItemIndex);p.pause()}
            swipe(-1)
            await("Left swipe did not advance queue"){p.currentMediaItemIndex==1&&texts().any{it.isShown&&it.text.toString()=="QA second song"}}
            swipe(1)
            await("Right swipe did not return to previous track"){p.currentMediaItemIndex==0&&texts().any{it.isShown&&it.text.toString()=="QA UI synthetic"}}
            swipe(1,true)
            main{assertEquals("Vertical scroll changed track",0,p.currentMediaItemIndex);assertFalse("Swipe unexpectedly started paused playback",p.playWhenReady)}
            await("Player tools missing after swipe"){control("Ещё")!=null}
            main{assertTrue(control("Ещё")!!.performClick())}
            clickSheetText("Переходы между песнями")
            val deadline=SystemClock.elapsedRealtime()+8000
            var visible=false
            while(SystemClock.elapsedRealtime()<deadline&&!visible){
                visible=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText("Умный DJ-переход · BPM и тональность")?.any{it.isVisibleToUser}==true
                if(!visible)SystemClock.sleep(100)
            }
            assertTrue("Smart DJ transition is not discoverable",visible)
            capture("transitions")
            clickSheetText("Плавное затухание и Crossfade")
            val liveDeadline=SystemClock.elapsedRealtime()+8000
            var live=false
            while(SystemClock.elapsedRealtime()<liveDeadline&&!live){
                live=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText("Плавные переходы")?.any{it.isVisibleToUser}==true
                if(!live)SystemClock.sleep(100)
            }
            assertTrue("Live transition settings not visible",live)
            capture("live-transitions")
            shell("input keyevent 4")
        }
    }
    @Test fun lyricsSearchKeepsGenericFallbacksWithinRequestBudget(){
        val q=LyricsMatch.Query("Песня (remix)","Автор")
        val paths=LyricsLookup.searchPaths(q)
        fun enc(s:String)=java.net.URLEncoder.encode(s,"UTF-8")
        assertTrue(paths.size<=6)
        assertEquals(paths.size,paths.distinct().size)
        assertEquals("search?track_name="+enc("Песня")+"&artist_name="+enc(q.artist),paths.first())
        assertTrue(paths.contains("search?track_name="+enc(q.title)+"&artist_name="+enc(q.artist)))
        assertTrue(paths.contains("search?q="+enc("Автор Песня (remix)")))
        assertTrue(paths.contains("search?q="+enc("Автор Песня")))
        val plain=LyricsLookup.searchPaths(LyricsMatch.Query("Песня",""))
        assertTrue(plain.size<=6)
        assertTrue(plain.contains("search?q="+enc("Песня")))
        assertEquals(plain.size,plain.distinct().size)
    }
    @Test fun emptyLyricsKeepsCatalogueAndOptionalToolsSeparate(){
        val prefs=c.getSharedPreferences("play_options",0);val had=prefs.contains("auto_lyrics");val prior=prefs.getBoolean("auto_lyrics",true)
        try{
            check(prefs.edit().putBoolean("auto_lyrics",false).commit())
            fixture(customLyrics=""){p->
                click("Текст")
                await("Primary catalogue action missing"){button("Найти текст песни")!=null&&button("Вставить текст")!=null&&button("Импортировать")!=null}
                main{
                    assertNull(button("Модели распознавания · скачать / настроить"));assertNull(button("Добавить субтитры"));assertFalse(p.playWhenReady)
                    val insert=button("Вставить текст")!!;val imported=button("Импортировать")!!
                    assertSame(insert.parent,imported.parent);assertTrue(insert.height>=48*c.resources.displayMetrics.density-1);assertTrue(imported.height>=48*c.resources.displayMetrics.density-1)
                    assertTrue(views(activity()!!.window.decorView).any{it.isShown&&it.contentDescription=="Инструменты текста"})
                }
                capture("lyrics-empty-simplified")
                click("Найти песню по фрагменту")
                await("Fragment input and search action missing") {
                    val root=inst.uiAutomation.rootInActiveWindow
                    root?.findAccessibilityNodeInfosByText("Поиск по словам")?.any{it.isVisibleToUser}==true &&
                        root.findAccessibilityNodeInfosByText("Искать по фрагменту").any{it.isClickable}
                }
                capture("fragment-search")
                // This clean-emulator test must exercise missing-model handling,
                // not launch a download or require network access.
                assertNull("Fixture must not have a preinstalled Whisper model",WhisperLocal.installed(c))
                val remembered="remembered phrase"
                // Hint text is not guaranteed to be indexed by AccessibilityNodeInfo text search.
                fun findNode(node:android.view.accessibility.AccessibilityNodeInfo?,predicate:(android.view.accessibility.AccessibilityNodeInfo)->Boolean):android.view.accessibility.AccessibilityNodeInfo?{
                    if(node==null)return null
                    if(node.isVisibleToUser&&predicate(node))return node
                    for(i in 0 until node.childCount)findNode(node.getChild(i),predicate)?.let{return it}
                    return null
                }
                fun queryField()=findNode(inst.uiAutomation.rootInActiveWindow){it.isEditable&&it.className?.toString()=="android.widget.EditText"}
                await("Fragment text field missing"){queryField()!=null}
                val input=queryField()?:error("Fragment text field disappeared")
                val args=android.os.Bundle().apply{putCharSequence(android.view.accessibility.AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,remembered)}
                assertTrue(input.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SET_TEXT,args))
                await("Typed query not visible"){queryField()?.text?.toString()==remembered}
                val action=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText("Распознать 10 секунд")?.firstOrNull{it.isVisibleToUser&&it.isClickable}
                    ?:error("Recognition action missing")
                assertTrue(action.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK))
                if(WhisperLocal.available){
                    await("Whisper model chooser missing"){inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText("Распознавание вокала")?.any{it.isVisibleToUser}==true}
                    val close=findNode(inst.uiAutomation.rootInActiveWindow){it.contentDescription?.toString()=="Закрыть меню"&&it.isClickable}?:error("Model chooser close missing")
                    assertTrue(close.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK))
                }
                await("Model chooser lost typed query"){
                    val root=inst.uiAutomation.rootInActiveWindow
                    queryField()?.text?.toString()==remembered &&
                        root?.findAccessibilityNodeInfosByText("Поиск по словам")?.any{it.isVisibleToUser}==true
                }
                capture("fragment-search-draft-retained")
            }
        }finally{prefs.edit().apply{if(had)putBoolean("auto_lyrics",prior)else remove("auto_lyrics")}.commit()}
    }
    @Test fun lyricFragmentSearchReadsOnlyWebResults(){
        val html="""<div data-type="web"><a href="/go/v1/first"><span class="search-snippet-title">A song</span></a></div>
            <div data-type="ad"><a href="https://example.org/ad"><span class="title">Ad</span></a></div>
            <div data-type="web"><a href="javascript:alert(1)"><span class="title">Bad</span></a></div>"""
        val hits=FragmentSearch.parse(org.jsoup.Jsoup.parse(html,"https://search.brave.com/"))
        assertEquals(listOf("A song"),hits.map{it.title})
        assertEquals("https://search.brave.com/go/v1/first",hits.single().url)
        assertFalse(FragmentSearch.url("слова & музыка").contains("&"))
    }
    @Test fun plainLyricsExposeOneTapAutomaticSync(){
        fixture(plainLyrics=true){p->
            click("Текст")
            await("Online timing search and both synchronization modes must be offered directly for plain lyrics"){
                button("Найти готовые тайминги онлайн")!=null &&
                    button("Быстрая синхронизация · один проход")!=null &&
                    button("Обычная синхронизация · может быть дольше")!=null
            }
            main{
                assertFalse("Opening lyrics should not start playback",p.playWhenReady)
                assertTrue("Plain reference text must remain visible",texts().any{it.isShown&&it.text.toString().contains("Первое второе третье")})
            }
            capture("lyrics-automatic-sync-entry")
            await("Translation action missing for plain lyrics"){button("Перевести текст")!=null}
            val raw="Первое второе третье\nСледующая строка"
            var id=""
            main{id=p.currentMediaItem!!.mediaId}
            val key=java.security.MessageDigest.getInstance("SHA-256").digest((id+"\u0000"+raw).toByteArray()).joinToString(""){"%02x".format(it.toInt() and 255)}
            val prefs=c.getSharedPreferences("translations",0)
            try{
                check(prefs.edit().putString(key,org.json.JSONArray(listOf("First second third","Next line")).toString()).commit())
                click("Музыка");click("Текст")
                await("Stored plain translation is not visible"){button("Убрать перевод")!=null&&texts().any{it.isShown&&it.text.toString().contains("First second third\nNext line")}}
                click("Скрыть перевод")
                await("Hiding removed the saved translation or kept it visible"){button("Показать перевод")!=null && prefs.contains(key) && texts().none{it.isShown&&it.text.toString().contains("First second third")}}
                click("Показать перевод")
                await("Restoring the translation failed"){button("Исправить перевод")!=null && texts().any{it.isShown&&it.text.toString().contains("First second third")}}
                capture("lyrics-plain-translation")
                click("Убрать перевод")
                await("Removing translation changed source or left translated text visible"){button("Убрать перевод")==null&&texts().any{it.isShown&&it.text.toString().contains(raw)}&&!prefs.contains(key)}
                main{assertFalse(p.playWhenReady);assertEquals(id,p.currentMediaItem!!.mediaId)}
            }finally{prefs.edit().remove(key).commit()}
        }
    }
    @Test fun savedTextSearchPagesAndQueryResetPreservePlayback(){
        val raw=(0..60).joinToString("\n"){i->
            val ms=i*400
            "[00:"+String.format(java.util.Locale.ROOT,"%02d.%03d",ms/1000,ms%1000)+"]мир "+(if(i==60)"последняя" else "строка")+" "+i
        }
        fixture(customLyrics=raw){p->
            click("Текст")
            var mediaId=""
            main{
                mediaId=p.currentMediaItem!!.mediaId;p.pause();p.seekTo(1200)
                assertTrue(views(activity()!!.window.decorView).first{it.isShown&&it.contentDescription=="Найти в сохранённом тексте"}.performClick())
            }
            fun editable(node:android.view.accessibility.AccessibilityNodeInfo?):android.view.accessibility.AccessibilityNodeInfo?{
                if(node==null)return null
                if(node.isVisibleToUser&&node.isEditable&&node.className?.toString()=="android.widget.EditText")return node
                for(i in 0 until node.childCount)editable(node.getChild(i))?.let{return it}
                return null
            }
            fun enter(query:String){
                val deadline=SystemClock.elapsedRealtime()+8000
                var entered=false
                while(!entered&&SystemClock.elapsedRealtime()<deadline){
                    val node=editable(inst.uiAutomation.rootInActiveWindow)
                    if(node!=null){
                        val args=android.os.Bundle().apply{putCharSequence(android.view.accessibility.AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,query)}
                        entered=node.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SET_TEXT,args)
                    }
                    if(!entered)SystemClock.sleep(100)
                }
                assertTrue("Search input not available",entered)
                val until=SystemClock.elapsedRealtime()+8000
                while(SystemClock.elapsedRealtime()<until){
                    if(editable(inst.uiAutomation.rootInActiveWindow)?.text?.toString()==query)return
                    SystemClock.sleep(100)
                }
                fail("Search query did not update")
            }
            fun visible(text:String){
                val until=SystemClock.elapsedRealtime()+8000
                while(SystemClock.elapsedRealtime()<until){
                    if(inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText(text)?.any{it.text?.toString()==text&&it.isVisibleToUser}==true)return
                    SystemClock.sleep(100)
                }
                fail("Expected search page: "+text)
            }
            enter("мир");clickSheetText("Найти фразу")
            visible("Найдено: 61 · 1–50")
            clickSheetText("Далее →")
            visible("Найдено: 61 · 51–61")
            capture("lyrics-search-second-page")
            clickSheetText("← Назад")
            visible("Найдено: 61 · 1–50")
            clickSheetText("Далее →")
            visible("Найдено: 61 · 51–61")
            enter("последняя");clickSheetText("Найти фразу")
            visible("Найдено: 1 · 1–1")
            clickSheetText("0:24 · мир последняя 60")
            await("Search page did not seek to exact stored mark"){p.currentPosition in 23900L..24100L}
            main{assertEquals(mediaId,p.currentMediaItem!!.mediaId);assertFalse(p.playWhenReady)}
            val rows=org.json.JSONArray(c.getSharedPreferences("library",0).getString("tracks","[]"))
            val entry=(0 until rows.length()).map{rows.getJSONObject(it)}.single{it.optString("uri")==mediaId}
            assertEquals("Search pagination changed original lyrics",raw,entry.optString("lyrics"))
        }
    }
    @Test fun manualWordTimingAndOffsetPreserveDraftUntilSave(){
        fixture { p->
            click("Текст")
            var id=""
            main{id=p.currentMediaItem!!.mediaId;p.pause();p.seekTo(1200)}
            fun stored():String{
                val arr=org.json.JSONArray(c.getSharedPreferences("library",0).getString("tracks","[]"))
                for(i in 0 until arr.length()){
                    val row=arr.getJSONObject(i)
                    if(row.optString("uri")==id)return row.optString("lyrics")
                }
                error("Fixture lyric missing")
            }
            val original=stored()
            // Verify saved-text search uses existing time marks, never writes the document.
            main{assertTrue(views(activity()!!.window.decorView).first{it.isShown&&it.contentDescription=="Найти в сохранённом тексте"}.performClick())}
            fun editable(node:android.view.accessibility.AccessibilityNodeInfo?):android.view.accessibility.AccessibilityNodeInfo?{
                if(node==null)return null
                if(node.isVisibleToUser&&node.isEditable&&node.className?.toString()=="android.widget.EditText")return node
                for(i in 0 until node.childCount)editable(node.getChild(i))?.let{return it}
                return null
            }
            val searchDeadline=SystemClock.elapsedRealtime()+8000
            var entered=false
            while(!entered&&SystemClock.elapsedRealtime()<searchDeadline){
                val root=inst.uiAutomation.rootInActiveWindow
                val inSearch=root?.findAccessibilityNodeInfosByText("Поиск по тексту")?.any{it.text?.toString()=="Поиск по тексту"&&it.isVisibleToUser}==true
                val input=if(inSearch)editable(root)else null
                if(input!=null){
                    val args=android.os.Bundle().apply{putCharSequence(android.view.accessibility.AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,"Следующая строка")}
                    entered=input.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SET_TEXT,args)
                }
                if(!entered)SystemClock.sleep(100)
            }
            assertTrue("Saved-text search field unavailable",entered)
            val queryDeadline=SystemClock.elapsedRealtime()+8000
            var queryVisible=false
            while(!queryVisible&&SystemClock.elapsedRealtime()<queryDeadline){
                queryVisible=editable(inst.uiAutomation.rootInActiveWindow)?.text?.toString()=="Следующая строка"
                if(!queryVisible)SystemClock.sleep(100)
            }
            assertTrue("Saved-text query not entered",queryVisible)
            clickSheetText("Найти фразу")
            val resultDeadline=SystemClock.elapsedRealtime()+8000
            var shownResult=false
            while(!shownResult&&SystemClock.elapsedRealtime()<resultDeadline){
                shownResult=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText("0:08 · Следующая строка")?.any{it.text?.toString()=="0:08 · Следующая строка"&&it.isVisibleToUser}==true
                if(!shownResult)SystemClock.sleep(100)
            }
            assertTrue("Saved-text result missing",shownResult)
            capture("lyrics-local-search")
            clickSheetText("0:08 · Следующая строка")
            await("Saved-text result did not seek to measured line"){p.currentPosition in 7900L..8100L}
            assertEquals("Search changed stored lyrics",original,stored())
            main{p.seekTo(1200)}
            fun tools(){
                val a=activity()?:error("No activity")
                val v=views(a.window.decorView).firstOrNull{it.isShown&&it.contentDescription=="Инструменты текста"}?:error("No lyric tools")
                assertTrue(v.performClick())
            }
            main{tools()}
            clickSheetText("Разметить слова под музыку")
            clickSheetText("Отметить слово")
            fun visible(text:String)=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText(text)?.any{it.text?.toString()==text&&it.isVisibleToUser}==true
            val until=SystemClock.elapsedRealtime()+8000
            var marked=false
            while(SystemClock.elapsedRealtime()<until&&!marked){marked=visible("Отмечено: 1 / 5");if(!marked)SystemClock.sleep(100)}
            assertTrue("Manual word editor did not mark media position",marked)
            assertEquals("Draft changed persisted lyrics",original,stored())
            capture("lyrics-word-editor")
            clickSheetText("Отменить последнее слово")
            shell("input keyevent 4")
            await("Lyrics screen missing after closing editor"){activity()!=null&&views(activity()!!.window.decorView).any{it.isShown&&it.contentDescription=="Инструменты текста"}}
            assertEquals("Dismissed draft changed text",original,stored())
            main{p.seekTo(1200);tools()}
            clickSheetText("Разметить строки под музыку")
            clickSheetText("Отметить строку")
            val lineUntil=SystemClock.elapsedRealtime()+8000
            var lineMarked=false
            while(SystemClock.elapsedRealtime()<lineUntil&&!lineMarked){lineMarked=visible("Отмечено: 1 / 2");if(!lineMarked)SystemClock.sleep(100)}
            assertTrue("Manual line editor did not capture one onset per line",lineMarked)
            assertEquals("Line draft changed persisted lyrics",original,stored())
            capture("lyrics-line-editor")
            shell("input keyevent 4")
            await("Lyrics screen missing after closing line editor"){activity()!=null&&views(activity()!!.window.decorView).any{it.isShown&&it.contentDescription=="Инструменты текста"}}
            assertEquals("Dismissed line draft changed lyrics",original,stored())
            main{tools()}
            clickSheetText("Исправить задержку текста")
            clickSheetText("Позже на 500 мс")
            assertEquals("Offset preview changed persisted lyrics",original,stored())
            capture("lyrics-offset-editor")
            clickSheetText("Сохранить поправку")
            await("Line and explicit word timestamps not shifted"){
                val raw=stored()
                raw.contains("[00:01.500]<00:01.500>")&&raw.contains("<00:02.500>")&&raw.contains("<00:03.500>")&&raw.contains("[00:08.500]")
            }
        }
    }
    @Test fun alternateLyricsSourceCanBeOpenedFromResults(){
        fixture { p->
            click("Текст")
            var id="";main{id=p.currentMediaItem!!.mediaId}
            fun stored():String{
                val rows=org.json.JSONArray(c.getSharedPreferences("library",0).getString("tracks","[]"))
                for(i in 0 until rows.length()){val r=rows.getJSONObject(i);if(r.optString("uri")==id)return r.optString("lyrics")}
                error("Fixture lyric missing")
            }
            val before=stored()
            main{
                val a=activity()?:error("No activity");val methods=a.javaClass.declaredMethods
                val track=methods.single{it.name=="current"&&it.parameterCount==0}.apply{isAccessible=true}.invoke(a)?:error("Missing track")
                val rev=methods.single{it.name=="lyricRevision"&&it.parameterCount==1}.apply{isAccessible=true}.invoke(a,track)
                val rows=listOf(LyricsLookup.Result("Wrong result","QA",30,null,"other words"))
                methods.single{it.name=="showLyricSearchResults"&&it.parameterCount==7}.apply{isAccessible=true}.invoke(a,track,rev,"QA UI synthetic","QA",rows,false,false)
            }
            clickSheetText("Другой источник текста · lyrics.ovh")
            await("Source disclosure not shown"){
                inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText("Сервис lyrics.ovh получит название и исполнителя")?.any{it.isVisibleToUser}==true
            }
            assertEquals("Opening alternate source modified lyrics",before,stored())
            shell("input keyevent 4")
            assertEquals("Dismissing consent modified lyrics",before,stored())
        }
    }
    @Test fun lyricPreviewDoesNotOverwriteUntilConfirmed(){
        fixture { p->
            click("Текст")
            var id=""
            main{id=p.currentMediaItem!!.mediaId}
            fun stored():String{
                val rows=org.json.JSONArray(c.getSharedPreferences("library",0).getString("tracks","[]"))
                for(i in 0 until rows.length()){val r=rows.getJSONObject(i);if(r.optString("uri")==id)return r.optString("lyrics")}
                error("Fixture lyric missing")
            }
            val old=stored()
            val fake=LyricsLookup.Result("QA UI synthetic","QA",30,"[00:02.000]Новый тестовый текст",null)
            fun openPreview(){
                val a=activity()?:error("No activity")
                val methods=a.javaClass.declaredMethods
                val track=methods.single{it.name=="current"&&it.parameterCount==0}.apply{isAccessible=true}.invoke(a)?:error("Missing current track")
                val rev=methods.single{it.name=="lyricRevision"&&it.parameterCount==1}.apply{isAccessible=true}.invoke(a,track)
                val back:()->Unit={}
                methods.single{it.name=="previewLyricResult"&&it.parameterCount==5}.apply{isAccessible=true}.invoke(a,track,rev,fake,LyricsMatch.Query("QA UI synthetic","QA"),back)
            }
            main{openPreview()}
            fun visible(text:String)=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText(text)?.any{it.text?.toString()==text&&it.isVisibleToUser}==true
            val until=SystemClock.elapsedRealtime()+8000
            var shown=false
            while(SystemClock.elapsedRealtime()<until&&!shown){shown=visible("Предпросмотр текста")&&visible("Новый тестовый текст");if(!shown)SystemClock.sleep(100)}
            assertTrue("Preview not visible",shown)
            assertEquals("Preview modified stored lyrics",old,stored())
            capture("lyrics-result-preview")
            shell("input keyevent 4")
            assertEquals("Dismissal modified stored lyrics",old,stored())
            main{openPreview()}
            clickSheetText("Использовать этот текст")
            await("Recording confirmation is missing"){visible("Синхронизация текста")}
            assertEquals("Candidate saved before recording confirmation",old,stored())
            clickSheetText("Подтверждаю ту же запись · использовать тайминг")
            await("Confirmed synced text not saved"){stored()==fake.synced}
        }
    }
    @Test fun inAppLyricSearchFormUsesTrackMetadata(){
        fixture {
            click("Текст")
            fun tools()=activity()?.window?.decorView?.let{views(it).firstOrNull{v->v.isShown&&v.contentDescription=="Инструменты текста"}}
            await("Lyrics tools not visible"){tools()!=null}
            main{assertTrue(tools()!!.performClick())}
            val menu=inst.uiAutomation.rootInActiveWindow
            val oldSearch=menu?.findAccessibilityNodeInfosByText("Найти синхронный текст (онлайн)").orEmpty()
            assertFalse("Redundant legacy search must be absent",oldSearch.any{it.isVisibleToUser})
            clickSheetText("Найти по названию и исполнителю…")
            fun hasText(value:String,field:Boolean=false):Boolean=inst.uiAutomation.rootInActiveWindow?.findAccessibilityNodeInfosByText(value)?.any{
                it.isVisibleToUser&&it.text?.toString()==value&&(!field||it.className?.toString()=="android.widget.EditText")
            }==true
            val until=SystemClock.elapsedRealtime()+8000
            var ready=false
            while(SystemClock.elapsedRealtime()<until&&!ready){
                ready=hasText("QA UI synthetic",true)&&hasText("QA",true)&&hasText("Найти текст")&&hasText("Поиск внутри плеера · LRCLIB")
                if(!ready)SystemClock.sleep(100)
            }
            assertTrue("In-app lyric query form must contain prefilled title, artist and search action",ready)
            capture("lyrics-search-form")
            shell("input keyevent 4")
        }
    }
    @Test fun catalogueJsonPreservesExplicitWordMarkersWithLegacyFallback(){
        val legacy="[00:02.000]First second\n[00:06.000]Third line"
        val yaml="""version: '1.0'
metadata:
  title: 'Test Song'
  artist: Artist
  duration_ms: 10000
lines:
  - text: 'First second'
    start_ms: 2000
    words:
      - text: "First "
        start_ms: 2000
      - text: second
        start_ms: 2750
  - text: Third line
    start_ms: 6000"""
        val json=org.json.JSONObject().put("trackName","Test Song").put("artistName","Artist")
            .put("duration",10).put("syncedLyrics",legacy).put("plainLyrics","First second\nThird line")
            .put("lyricsfile",yaml).put("hasWordSync",true)
        val r=LyricsLookup.row(json)!!
        val cues=Lrc.parse(r.synced!!)
        assertEquals(listOf(2000L,6000L),cues.map{it.ms})
        assertEquals(listOf(2000L,2750L),WordLyrics.parse(cues[0]).words.map{it.ms})
        assertEquals("First second",WordLyrics.parse(cues[0]).text)
        assertTrue(WordLyrics.parse(cues[1]).words.isEmpty())
        assertEquals("First second\nThird line",r.plain)
        json.put("hasWordSync",false);assertEquals(legacy,LyricsLookup.row(json)!!.synced)
        json.put("hasWordSync",true).put("lyricsfile",yaml.replace("2750","6500"))
        assertEquals(legacy,LyricsLookup.row(json)!!.synced)
        json.remove("lyricsfile");assertEquals(legacy,LyricsLookup.row(json)!!.synced)
    }
    @Test fun importedVttWordTimesAndBlockEditorPersistOnAndroid(){
        val vtt="WEBVTT\n\n00:01.000 --> 00:03.900\nПервое <00:02.000>второе <00:03.000>третье\n\n00:04.000 --> 00:06.900\nСтрока два\n\n00:07.000 --> 00:09.900\nСтрока три\n\n00:10.000 --> 00:12.000\nСтрока четыре\n\n00:24.000 --> 00:27.000\nФинал"
        val imported=SubtitleFileImport.decode(vtt.toByteArray(),"fixture.vtt",durationMs=30000)
        assertEquals(5,imported.cues);assertEquals(2,imported.wordMarkers)
        fixture(customLyrics=imported.raw){p->
            click("Текст")
            fun seekTo(ms:Long){main{p.pause();p.seekTo(ms)};await("Expected paused audio position $ms"){!p.isPlaying&&p.currentPosition==ms}}
            seekTo(2500)
            await("Imported explicit word marker not rendered"){
                texts().any{v->val text=v.text as? Spanned?:return@any false
                    text.toString().startsWith("Первое второе третье")&&text.getSpans(0,text.length,UnderlineSpan::class.java).any{span->text.subSequence(text.getSpanStart(span),text.getSpanEnd(span)).toString().trim()=="второе"}}
            }
            capture("imported-vtt-karaoke")
            seekTo(0)
            var mediaId=""
            main{mediaId=p.currentMediaItem!!.mediaId;assertTrue(views(activity()!!.window.decorView).first{it.isShown&&it.contentDescription=="Инструменты текста"}.performClick())}
            clickSheetText("Исправить отдельный блок строк")
            fun dialogAction(text:String){
                val until=SystemClock.elapsedRealtime()+8000
                while(SystemClock.elapsedRealtime()<until){
                    val root=inst.uiAutomation.rootInActiveWindow
                    val action=root?.findAccessibilityNodeInfosByText(text)?.firstOrNull{it.text?.toString()==text&&it.isClickable&&it.isVisibleToUser&&it.isEnabled}
                    if(action!=null&&action.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK))return
                    fun scroll(n:android.view.accessibility.AccessibilityNodeInfo?):Boolean{
                        if(n==null)return false
                        if(n.isScrollable&&n.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_FORWARD))return true
                        for(i in 0 until n.childCount)if(scroll(n.getChild(i)))return true
                        return false
                    }
                    scroll(root);SystemClock.sleep(120)
                }
                fail("Block action unavailable: $text")
            }
            seekTo(1500);dialogAction("Отметить начало строки")
            seekTo(7500);dialogAction("Отметить начало строки")
            // Fine-adjust the last measured anchor, then the first; audio position is unchanged.
            dialogAction("−100 мс")
            dialogAction("Правка: последняя")
            dialogAction("+100 мс")
            capture("lyric-block-editor")
            dialogAction("Сохранить блок")
            val expected=LyricBlockTiming.apply(imported.raw,LyricRetiming.Anchor(1000,1600),LyricRetiming.Anchor(10000,7400),30000)!!
            await("Block correction not persisted"){
                val rows=org.json.JSONArray(c.getSharedPreferences("library",0).getString("tracks","[]"))
                (0 until rows.length()).map{rows.getJSONObject(it)}.any{it.optString("uri")==mediaId&&it.optString("lyrics")==expected}
            }
            assertEquals(24000L,Lrc.parse(expected).last().ms)
            main{assertFalse(p.playWhenReady);assertEquals(mediaId,p.currentMediaItem!!.mediaId)}
        }
    }
    @Test fun karaokeActualWordSpansSeekAndFollowToggle(){
        fixture { p->
            click("Текст")
            main{p.pause();p.seekTo(2500)}
            fun underline(word:String):Boolean=texts().any{v->val s=v.text as? Spanned?:return@any false
                s.toString().startsWith("Первое второе третье")&&s.getSpans(0,s.length,UnderlineSpan::class.java).any{span->s.subSequence(s.getSpanStart(span),s.getSpanEnd(span)).toString().trim()==word}}
            await("Expected actual second-word underline"){underline("второе")}
            await("Karaoke must distinguish current word and upcoming words"){
                texts().any{v->
                    val s=v.text as? Spanned?:return@any false
                    if(!s.toString().startsWith("Первое второе третье"))return@any false
                    val spans=s.getSpans(0,s.length,android.text.style.ForegroundColorSpan::class.java)
                    val active=spans.any{span->s.subSequence(s.getSpanStart(span),s.getSpanEnd(span)).toString().trim()=="второе"&&span.foregroundColor!=android.graphics.Color.WHITE}
                    val expected=AppPalette.find(c.getSharedPreferences("appearance",0).getString("theme",null)).future
                    val future=spans.any{span->s.subSequence(s.getSpanStart(span),s.getSpanEnd(span)).toString().trim()=="третье"&&span.foregroundColor==expected}
                    active&&future
                }
            }
            capture("karaoke-word")
            click("Автопрокрутка: вкл.")
            await("Follow off not reflected"){button("Автопрокрутка: выкл.")!=null}
            main{p.seekTo(1000)}
            await("Backward seek left stale active word"){underline("Первое")}
            click("Музыка");click("Текст")
            await("Follow preference lost after leaving lyrics"){button("Автопрокрутка: выкл.")!=null}
            click("Автопрокрутка: выкл.")
            await("Follow on not restored"){button("Автопрокрутка: вкл.")!=null}
            capture("karaoke-seek")
        }
    }
}
