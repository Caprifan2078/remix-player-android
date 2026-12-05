package app.remix.player

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.core.content.FileProvider
import org.junit.Test
import org.junit.Assert.*
import org.junit.runner.RunWith
import java.io.File
import java.io.ByteArrayOutputStream
import java.io.ByteArrayInputStream
import java.security.MessageDigest
import java.util.zip.ZipInputStream
import kotlin.math.sin

/** Real Android filesystem, FileProvider and MediaCodec; generated audio only. */
@RunWith(AndroidJUnit4::class)
class StudioAcceptanceTest {
    private val c=InstrumentationRegistry.getInstrumentation().targetContext
    @Test fun listeningHistoryPersistsMoreThanTwoThousandTracks(){
        val c=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().targetContext
        val name="qa-history-"+System.nanoTime()+".db"
        val db=ListeningHistoryDb(c,name)
        try{
            db.importRows((0 until 3501).map{ListeningStats.Entry("track"+it,1000L,it.toLong())})
            db.record("track0",5000,5000)
            db.importRows(listOf(ListeningStats.Entry("track0",100,100)))
            assertEquals(3501,db.read().size)
            assertEquals(6000L,db.read().first{it.id=="track0"}.playedMs)
            db.close()
            ListeningHistoryDb(c,name).use{again->
                assertEquals(3501,again.read().size)
                assertEquals("track0",again.read().first().id)
            }
        }finally{db.close();c.deleteDatabase(name)}
    }
    @Test fun onlineCatalogPermissionAndRemixLyrics(){
        val rows=AudiusCatalog.parse("""{"data":[{"id":"abc","title":"Free","is_downloadable":true,"is_streamable":true,"download_conditions":null},{"id":"def","title":"Gated","is_downloadable":true,"download_conditions":{"purchase":{}}},{"id":"xyz","title":"Denied","is_downloadable":false},{"id":"../bad","title":"Invalid","is_downloadable":true},{"id":"ghi","title":"Access denied","is_downloadable":true,"access":{"download":false}}]}""")
        assertEquals(4,rows.size)
        assertEquals(listOf("abc"),rows.filter{it.downloadable}.map{it.id})
        assertTrue(AudiusCatalog.downloadUrl(rows.first()).endsWith("/abc/download"))
        assertTrue(runCatching{AudiusCatalog.downloadUrl(rows[1])}.isFailure)
        for(title in listOf("Песня (Sped Up)","Песня · Nightcore","Песня - Slowed + Reverb","Песня (Remix)")){
            assertEquals("Песня",LyricsMatch.originalQuery(LyricsMatch.Query(title,"Автор")).title)
        }
        assertEquals("The Remix of Love",LyricsMatch.originalQuery(LyricsMatch.Query("The Remix of Love","Author")).title)
        assertEquals(1.2,LyricsMatch.confirmedRatio(120,100000)!!,0.0001)
        assertNull(LyricsMatch.confirmedRatio(120,10000))
        assertNull(LyricsMatch.choose(LyricsMatch.Query("Песня","Автор"),100,listOf(LyricsMatch.Candidate("Песня","Автор",120,true))))
    }
    @Test fun directEffectExportsAreExactAndPreservePreviousFiles(){
        val dir=folder()
        try{
            val input=File(dir,"source.pcm")
            raw(input,88200)
            val bytes=input.readBytes()
            val out=File(dir,"direct.wav")
            EffectRender.render(input,out,Presets.all.first())
            assertEquals(44L+input.length(),out.length())
            assertArrayEquals(bytes,out.readBytes().copyOfRange(44,out.length().toInt()))
            val before=hash(out)
            val bass=Presets.all.first{it.name=="Bass Boost"}
            assertTrue(AudioPassPolicy.directOffline(bass.speed,bass.pitch))
            val failed=runCatching{EffectRender.render(input,out,bass){n->if(n>=1)throw java.io.IOException("QA simulated cancellation")}}
            assertTrue(failed.isFailure)
            assertEquals("Existing destination lost on interrupted export",before,hash(out))
            assertTrue(dir.listFiles()!!.none{it.name.endsWith(".part")||it.name.startsWith("pitch-")||it.name.startsWith("stretch-")})
            EffectRender.render(input,out,bass)
            assertEquals(44L+input.length(),out.length())
            assertNotEquals(before,hash(out))
            assertArrayEquals(bytes,input.readBytes())
            val eq=GraphicEq(44100,2,List(10){12f})
            val frame=FloatArray(2)
            repeat(44100){i->
                frame[0]=(.99*sin(2*Math.PI*750*i/44100)).toFloat()
                frame[1]=frame[0]*.37f
                eq.frame(frame)
                assertTrue(frame.all{it.isFinite()&&kotlin.math.abs(it)<=AudioPassPolicy.EQ_CEILING+1e-6f})
                assertTrue(kotlin.math.abs(frame[1]-frame[0]*.37f)<2e-6f)
            }
        }finally{dir.deleteRecursively()}
    }
    @Test fun widgetPalettesFormatsAndPrefsAreIndependent(){
        val inst=InstrumentationRegistry.getInstrumentation()
        val ids=listOf(-1001,-1002)
        val a=WidgetAppearance.Config(2,WidgetAppearance.Format.COVER,false,true)
        val b=WidgetAppearance.Config(4,WidgetAppearance.Format.BATTERY,true,false)
        try{
            assertTrue(WidgetAppearanceStore.write(c,ids[0],a))
            assertTrue(WidgetAppearanceStore.write(c,ids[1],b))
            assertEquals(a,WidgetAppearanceStore.read(c,ids[0]))
            assertEquals(b,WidgetAppearanceStore.read(c,ids[1]))
            inst.runOnMainSync{
                for((width,height) in listOf(180 to 64,230 to 160,280 to 208)){
                    for(palette in WidgetAppearance.palettes.indices)for(format in WidgetAppearance.Format.values()){
                        val config=WidgetAppearance.Config(palette,format)
                        val view=PulseWidget.testAppearance(c,width,height,config).apply(c,android.widget.FrameLayout(c))
                        val density=c.resources.displayMetrics.density
                        view.measure(android.view.View.MeasureSpec.makeMeasureSpec((width*density).toInt(),android.view.View.MeasureSpec.EXACTLY),android.view.View.MeasureSpec.makeMeasureSpec((height*density).toInt(),android.view.View.MeasureSpec.EXACTLY))
                        view.layout(0,0,view.measuredWidth,view.measuredHeight)
                        val title=view.findViewById<android.widget.TextView>(R.id.widget_title)
                        assertTrue("Palette $palette format $format",title.width>0&&title.height>0)
                        assertEquals(android.graphics.Color.parseColor(WidgetAppearance.palettes[palette].text),title.currentTextColor)
                        val rows=WidgetAppearance.rows(config,width>=230&&height>=160,width>=280&&height>=208)
                        for((id,visible) in listOf(R.id.widget_art to rows.art,R.id.widget_progress to rows.seek,R.id.widget_effects to rows.effects,R.id.widget_battery_parts to rows.battery,R.id.widget_studio to rows.studio)){
                            val item=view.findViewById<android.view.View>(id)
                            assertEquals("Palette $palette format $format id $id",if(visible)android.view.View.VISIBLE else android.view.View.GONE,item.visibility)
                            if(visible){
                                val rect=android.graphics.Rect(0,0,item.width,item.height)
                                (view as android.view.ViewGroup).offsetDescendantRectToMyCoords(item,rect)
                                assertTrue("Visible widget row is clipped: $format $width x $height",item.width>0&&item.height>0&&android.graphics.Rect(0,0,view.width,view.height).contains(rect))
                            }
                        }
                    }
                }
            }
        }finally{ids.forEach{WidgetAppearanceStore.remove(c,it)}}
        assertEquals(WidgetAppearance.Config(),WidgetAppearanceStore.read(c,ids[0]))
    }
    @Test fun widgetPreviewAndDedicatedFormatsKeepTheirSize(){
        val inst=InstrumentationRegistry.getInstrumentation()
        inst.runOnMainSync{
            val density=c.resources.displayMetrics.density
            fun dp(v:Int)=(v*density+.5f).toInt()
            for((width,height) in listOf(160 to 64,180 to 64,230 to 160,280 to 208,360 to 240)){
                for(mini in listOf(false,true)){
                    val (w,h)=WidgetPolicy.previewSize(width,height,mini)
                    assertEquals(if(mini)WidgetPolicy.Size.COMPACT else WidgetPolicy.size(width,height),WidgetPolicy.size(w,h))
                    val config=WidgetAppearance.Config(format=WidgetAppearance.Format.COVER)
                    val v=PulseWidget.previewAppearance(c,config,w,h).apply(c,android.widget.FrameLayout(c))
                    val art=v.findViewById<android.view.View>(R.id.widget_art)
                    if(h>=160)assertEquals(dp(if(h>=208)80 else 60),art.layoutParams.width)
                    assertEquals(if(h>=160)android.view.View.VISIBLE else android.view.View.GONE,art.visibility)
                    val battery=PulseWidget.testAppearance(c,w,h,WidgetAppearance.Config(format=WidgetAppearance.Format.BATTERY)).apply(c,android.widget.FrameLayout(c))
                    val row=battery.findViewById<android.view.View>(R.id.widget_output_row)
                    assertEquals(if(h>=160)android.view.View.VISIBLE else android.view.View.GONE,row.visibility)
                    if(h>=160)assertEquals(dp(if(h>=208)42 else 24),row.layoutParams.height)
                }
            }
        }
    }
    @Test fun compactWidgetTitleAndPrimaryTransportGeometry(){
        val inst=InstrumentationRegistry.getInstrumentation()
        inst.runOnMainSync{
            val cfg=android.content.res.Configuration(c.resources.configuration).apply{fontScale=1f}
            val context=c.createConfigurationContext(cfg)
            val density=context.resources.displayMetrics.density
            fun dp(n:Int)=(n*density+.5f).toInt()
            for((w,h) in listOf(180 to 64,230 to 160,280 to 208)){
                val view=PulseWidget.previewAppearance(context,WidgetAppearance.Config(2,WidgetAppearance.Format.AUTO),w,h).apply(context,android.widget.FrameLayout(context))
                view.measure(android.view.View.MeasureSpec.makeMeasureSpec(dp(w),android.view.View.MeasureSpec.EXACTLY),android.view.View.MeasureSpec.makeMeasureSpec(dp(h),android.view.View.MeasureSpec.EXACTLY))
                view.layout(0,0,dp(w),dp(h))
                val title=view.findViewById<android.widget.TextView>(R.id.widget_title)
                val play=view.findViewById<android.view.View>(R.id.widget_play)
                assertEquals(play.width,play.height)
                assertTrue(play.hasOnClickListeners())
                if(w==180){
                    assertTrue(title.width>=dp(63))
                    assertTrue(title.lineCount in 1..2)
                    assertTrue((0 until title.lineCount).all{title.layout.getEllipsisCount(it)==0})
                }
            }
        }
    }
    @Test fun renderWidgetPreviewsForVisualReview(){
        val inst=InstrumentationRegistry.getInstrumentation()
        data class Shot(val name:String,val width:Int,val height:Int,val palette:Int,val format:WidgetAppearance.Format)
        val shots=listOf(
            Shot("widget-compact",180,64,1,WidgetAppearance.Format.MINIMAL),
            Shot("widget-adaptive",230,160,0,WidgetAppearance.Format.AUTO),
            Shot("widget-cover",280,208,2,WidgetAppearance.Format.COVER),
            Shot("widget-battery",280,208,3,WidgetAppearance.Format.BATTERY),
            Shot("widget-effects",280,208,4,WidgetAppearance.Format.EFFECTS),
            Shot("widget-studio",280,208,5,WidgetAppearance.Format.STUDIO))
        inst.runOnMainSync{
            val density=c.resources.displayMetrics.density
            val speed=WidgetPolicy.previewSize(360,240,false,true)
            assertEquals(WidgetPolicy.Size.MIX,WidgetPolicy.size(speed.first,speed.second))
            for(shot in shots){
                val config=WidgetAppearance.Config(shot.palette,shot.format)
                val view=PulseWidget.previewAppearance(c,config,shot.width,shot.height).apply(c,android.widget.FrameLayout(c))
                val w=(shot.width*density+.5f).toInt();val h=(shot.height*density+.5f).toInt()
                view.measure(android.view.View.MeasureSpec.makeMeasureSpec(w,android.view.View.MeasureSpec.EXACTLY),android.view.View.MeasureSpec.makeMeasureSpec(h,android.view.View.MeasureSpec.EXACTLY))
                view.layout(0,0,w,h)
                if(shot.height>=208){
                    val times=view.findViewById<android.widget.TextView>(R.id.widget_times)
                    assertEquals(android.view.View.VISIBLE,times.visibility)
                    assertEquals("1:24 / 3:20",times.text.toString())
                }
                val bitmap=android.graphics.Bitmap.createBitmap(w,h,android.graphics.Bitmap.Config.ARGB_8888)
                try{
                    view.draw(android.graphics.Canvas(bitmap))
                    File(c.filesDir,"qa-"+shot.name+".png").outputStream().use{
                        assertTrue(bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG,100,it))
                    }
                }finally{bitmap.recycle()}
            }
        }
    }
    @Test fun expandedWidgetLargeFontPreservesAccessibleMetadata(){
        val inst=InstrumentationRegistry.getInstrumentation()
        inst.runOnMainSync{
            for(scale in listOf(1f,1.3f,1.5f,2f)){
                val cfg=android.content.res.Configuration(c.resources.configuration).apply{fontScale=scale}
                val context=c.createConfigurationContext(cfg)
                for((width,height) in listOf(230 to 160,280 to 208)){
                    val view=PulseWidget.testView(context,width,height).apply(context,android.widget.FrameLayout(context))
                    val title=view.findViewById<android.widget.TextView>(R.id.widget_title)
                    val artist=view.findViewById<android.widget.TextView>(R.id.widget_artist)
                    assertEquals("QA Track",title.text.toString())
                    assertEquals("QA Track · QA Artist · Nightcore + Bass",title.contentDescription.toString())
                    assertEquals(if(scale>=1.3f)android.view.View.GONE else android.view.View.VISIBLE,artist.visibility)
                    val density=context.resources.displayMetrics.density
                    view.measure(android.view.View.MeasureSpec.makeMeasureSpec((width*density).toInt(),android.view.View.MeasureSpec.EXACTLY),android.view.View.MeasureSpec.makeMeasureSpec((height*density).toInt(),android.view.View.MeasureSpec.EXACTLY))
                    view.layout(0,0,view.measuredWidth,view.measuredHeight)
                    assertTrue("fontScale=$scale title empty",title.width>0&&title.height>0)
                    val rect=android.graphics.Rect(0,0,title.width,title.height)
                    (view as android.view.ViewGroup).offsetDescendantRectToMyCoords(title,rect)
                    assertTrue("fontScale=$scale title outside root",android.graphics.Rect(0,0,view.width,view.height).contains(rect))
                }
            }
        }
    }

    private fun folder()=File(File(c.filesDir,"mixes").apply{mkdirs()},"qa-studio-"+java.util.UUID.randomUUID()).apply{check(mkdirs())}
    private fun raw(f:File,n:Int=44100,freq:Double=440.0){
        f.outputStream().buffered().use{w->repeat(n){i->val v=(sin(2*Math.PI*i*freq/44100)*4000).toInt().toShort();StemCore.writeShort(w,v);StemCore.writeShort(w,(-v).toShort())}}
    }
    private fun wav(raw:File,out:File){
        out.outputStream().buffered().use{w->StemCore.header(w,raw.length()/4);raw.inputStream().use{it.copyTo(w)}}
    }
    private fun decode(f:File,dst:File)=StemEngine.decode(c,FileProvider.getUriForFile(c,"app.remix.player.files",f),dst)
    private fun hash(f:File)=MessageDigest.getInstance("SHA-256").digest(f.readBytes()).joinToString(""){"%02x".format(it)}
    @Test fun waveformFallbackIsVisibleAndTracksPosition(){
        val inst=InstrumentationRegistry.getInstrumentation()
        inst.runOnMainSync{
            val view=WaveSeekBar(c);view.max=1000;view.progress=500
            val density=c.resources.displayMetrics.density
            val width=(300*density).toInt();val height=(48*density).toInt()
            view.measure(android.view.View.MeasureSpec.makeMeasureSpec(width,android.view.View.MeasureSpec.EXACTLY),android.view.View.MeasureSpec.makeMeasureSpec(height,android.view.View.MeasureSpec.EXACTLY))
            view.layout(0,0,width,height)
            val bitmap=android.graphics.Bitmap.createBitmap(width,height,android.graphics.Bitmap.Config.ARGB_8888)
            val canvas=android.graphics.Canvas(bitmap)
            val left=view.paddingLeft;val right=width-view.paddingRight;val middle=(left+right)/2;val y=(view.paddingTop+height-view.paddingBottom)/2
            try{
                canvas.drawColor(0xff101019.toInt());view.draw(canvas)
                assertEquals("Fallback played track",0xffc0b0ff.toInt(),bitmap.getPixel((left+middle)/2,y))
                assertEquals("Fallback remaining track",0xff70677e.toInt(),bitmap.getPixel((middle+right)/2,y))
                assertEquals("Fallback playhead",0xffe8dfff.toInt(),bitmap.getPixel(middle,y))
                view.setWaveform(FloatArray(160){.5f});canvas.drawColor(0xff101019.toInt());view.draw(canvas)
                assertEquals("Waveform playhead",0xffe8dfff.toInt(),bitmap.getPixel(middle,y))
                view.progress=250;canvas.drawColor(0xff101019.toInt());view.draw(canvas)
                assertEquals("Updated playhead",0xffe8dfff.toInt(),bitmap.getPixel(left+(right-left)/4,y))
                view.setWaveform(null);view.progress=750;canvas.drawColor(0xff101019.toInt());view.draw(canvas)
                assertEquals("Fallback after clearing waveform",0xffe8dfff.toInt(),bitmap.getPixel(left+(right-left)*3/4,y))
            }finally{bitmap.recycle()}
        }
    }
    @Test fun allOfflineEffectsAndAndroidDecoder(){
        val dir=folder()
        try{
            val input=File(dir,"input.pcm");raw(input,22050);val expected=hash(input)
            val inst=InstrumentationRegistry.getInstrumentation()
            inst.runOnMainSync{
                for((width,height) in listOf(120 to 64,180 to 64,230 to 160,280 to 208)){
                    val view=PulseWidget.testView(c,width,height).apply(c,android.widget.FrameLayout(c))
                    assertEquals("QA Track",view.findViewById<android.widget.TextView>(R.id.widget_title).text.toString())
                    assertEquals(if(width>=230&&height>=160)android.view.View.VISIBLE else android.view.View.GONE,view.findViewById<android.view.View>(R.id.widget_effects).visibility)
                    assertEquals(if(width>=280&&height>=208)android.view.View.VISIBLE else android.view.View.GONE,view.findViewById<android.view.View>(R.id.widget_studio).visibility)
                    val density=c.resources.displayMetrics.density
                    view.measure(android.view.View.MeasureSpec.makeMeasureSpec((width*density).toInt(),android.view.View.MeasureSpec.EXACTLY),android.view.View.MeasureSpec.makeMeasureSpec((height*density).toInt(),android.view.View.MeasureSpec.EXACTLY))
                    view.layout(0,0,view.measuredWidth,view.measuredHeight)
                    assertTrue(view.findViewById<android.view.View>(R.id.widget_play).width>0)
                    // Check every visible control, including nested buttons, against root bounds.
                    val controls=listOf(R.id.widget_battery_left,R.id.widget_battery_right,R.id.widget_battery_case,R.id.widget_seek_0,R.id.widget_seek_1,R.id.widget_seek_2,R.id.widget_seek_3,R.id.widget_seek_4,R.id.widget_progress,R.id.widget_art,R.id.widget_title,R.id.widget_artist,R.id.widget_prev,R.id.widget_play,R.id.widget_next,R.id.widget_back10,R.id.widget_quarter,R.id.widget_middle,R.id.widget_threequarters,R.id.widget_forward10,R.id.widget_speed80,R.id.widget_speed100,R.id.widget_speed125,R.id.widget_speed150,R.id.widget_fast,R.id.widget_night,R.id.widget_slow,R.id.widget_edit,R.id.widget_queue)
                    val group=view as android.view.ViewGroup
                    val rootBounds=android.graphics.Rect(0,0,view.width,view.height)
                    val placed=mutableListOf<android.graphics.Rect>()
                    for(id in controls){
                        val child=view.findViewById<android.view.View>(id)
                        var ancestor:android.view.View?=child;var visible=true
                        while(ancestor!=null){if(ancestor.visibility!=android.view.View.VISIBLE){visible=false;break};if(ancestor===view)break;ancestor=ancestor.parent as? android.view.View}
                        if(!visible)continue
                        val bounds=android.graphics.Rect(0,0,child.width,child.height)
                        group.offsetDescendantRectToMyCoords(child,bounds)
                        val label=c.resources.getResourceEntryName(id)
                        assertTrue("$width x $height: $label empty",!bounds.isEmpty)
                        assertTrue("$width x $height: $label clipped: $bounds",rootBounds.contains(bounds))
                        assertTrue("$width x $height: $label overlaps another control",placed.none{android.graphics.Rect.intersects(it,bounds)})
                        placed.add(bounds)
                    }
                    assertTrue(view.findViewById<android.view.View>(R.id.widget_art) is android.widget.ImageView)
                    assertEquals(if(width>=230&&height>=160)android.view.View.VISIBLE else android.view.View.GONE,view.findViewById<android.view.View>(R.id.widget_detail).visibility)
                    assertNotNull(view.findViewById<android.view.View>(R.id.widget_speed125));assertNotNull(view.findViewById<android.view.View>(R.id.widget_middle))
                    assertEquals(android.view.View.GONE,view.findViewById<android.view.View>(R.id.widget_middle).visibility)
                    assertTrue(view.findViewById<android.view.View>(R.id.widget_progress) is android.widget.ProgressBar)
                }
            }
            println("PASS Android: four actual RemoteViews layout inflations, visibility and non-overlapping control bounds")
            assertEquals(50,Presets.all.size)
            assertEquals(50,Presets.all.map{it.name}.distinct().size)
            for((i,preset) in Presets.all.withIndex()){
                val out=File(dir,"effect.wav");val pcm=File(dir,"decoded.pcm")
                EffectRender.render(input,out,preset)
                assertEquals(preset.name,EffectRender.outputBytes(input.length()/4,preset),out.length())
                assertEquals(preset.name,(out.length()-44)/4,decode(out,pcm))
                assertArrayEquals(preset.name,out.readBytes().copyOfRange(44,out.length().toInt()),pcm.readBytes())
                if(i==0)assertArrayEquals(input.readBytes(),pcm.readBytes())
                out.delete();pcm.delete()
            }
            assertEquals(expected,hash(input))
            assertTrue(dir.listFiles()!!.none{it.name.startsWith("pitch-")||it.name.startsWith("stretch-")})
            println("PASS Android: 50 effect exports + independent MediaCodec WAV decode")
        }finally{dir.deleteRecursively()}
    }
    @androidx.media3.common.util.UnstableApi
    @Test fun realCrossfadeContinuesIncomingAndCancelsOnSeek(){
        val dir=folder()
        val inst=InstrumentationRegistry.getInstrumentation()
        val pcm=File(dir,"crossfade.pcm")
        val first=File(dir,"a.wav");val second=File(dir,"b.wav")
        var player:androidx.media3.exoplayer.ExoPlayer?=null
        var coordinator:LiveOverlap?=null
        try{
            raw(pcm,44100*14,440.0);wav(pcm,first)
            raw(pcm,44100*14,660.0);wav(pcm,second)
            val uriA=FileProvider.getUriForFile(c,"app.remix.player.files",first)
            val uriB=FileProvider.getUriForFile(c,"app.remix.player.files",second)
            inst.runOnMainSync{
                val p=androidx.media3.exoplayer.ExoPlayer.Builder(c).build();player=p
                p.setAudioAttributes(androidx.media3.common.AudioAttributes.Builder().setUsage(androidx.media3.common.C.USAGE_MEDIA).setContentType(androidx.media3.common.C.AUDIO_CONTENT_TYPE_MUSIC).build(),false)
                p.setMediaItems(listOf(
                    androidx.media3.common.MediaItem.Builder().setUri(uriA).setMediaId("crossfade-a").build(),
                    androidx.media3.common.MediaItem.Builder().setUri(uriB).setMediaId("crossfade-b").build()
                ),0,5500)
                coordinator=LiveOverlap(c,p)
                p.prepare();p.play()
            }
            var firstAudible=-1L;var lastAudible=-1L;var mixed=false;var done=false
            val deadline=android.os.SystemClock.elapsedRealtime()+26000
            while(!done&&android.os.SystemClock.elapsedRealtime()<deadline){
                inst.runOnMainSync{
                    val p=player!!
                    val owned=coordinator!!.tick(3000,true)
                    if(p.currentMediaItemIndex==0&&owned&&p.volume<.9f)mixed=true
                    if(p.currentMediaItemIndex==1&&p.isPlaying&&p.volume>.2f){
                        val position=p.currentPosition
                        if(firstAudible<0)firstAudible=position
                        if(lastAudible>=0)assertTrue("Incoming restarted after audible handoff: $lastAudible -> $position",position+200>=lastAudible)
                        lastAudible=position
                        done=!owned&&p.volume>.98f&&position>firstAudible+350
                    }
                    assertNull(p.playerError)
                }
                android.os.SystemClock.sleep(25)
            }
            assertTrue("No audible overlap before transition",mixed)
            assertTrue("Incoming intro replayed: first audible position $firstAudible",firstAudible>=1000)
            assertTrue("Handoff never completed",done)
            println("PASS Android crossfade: incoming first audible position=$firstAudible ms, no sampled backward restart")
            inst.runOnMainSync{
                val p=player!!;coordinator!!.close()
                p.seekTo(0,8500);coordinator=LiveOverlap(c,p);p.play()
            }
            var cancelled=false
            val cancelDeadline=android.os.SystemClock.elapsedRealtime()+12000
            while(!cancelled&&android.os.SystemClock.elapsedRealtime()<cancelDeadline){
                inst.runOnMainSync{
                    val p=player!!;val owned=coordinator!!.tick(3000,true)
                    if(owned&&p.currentMediaItemIndex==0&&p.volume<.9f){
                        p.seekTo(0,3000)
                        coordinator!!.tick(3000,true)
                        assertTrue("Volume remained attenuated after manual seek",p.volume>.98f)
                        assertEquals(0,p.currentMediaItemIndex)
                        cancelled=true
                    }
                }
                android.os.SystemClock.sleep(25)
            }
            assertTrue("Never entered overlap for manual seek test",cancelled)
        }finally{
            inst.runOnMainSync{coordinator?.close();player?.release()}
            dir.deleteRecursively()
        }
    }
    @Test fun thirtyGenresDistinctDecodableAndNonSilent(){
        val dir=folder()
        try{
            val input=File(dir,"input.pcm");raw(input,88200)
            val before=hash(input);val hashes=mutableSetOf<String>()
            assertEquals(32,GenreEngine.styles.size)
            for(style in GenreEngine.styles){
                val out=File(dir,"genre.wav");val pcm=File(dir,"decoded.pcm")
                GenreEngine.renderFromMix(input,out,style,120.0,0.0,emptyList(),listOf(.1))
                assertEquals(style.name,88200L,decode(out,pcm))
                assertTrue(style.name,pcm.readBytes().any{it!=0.toByte()})
                assertTrue("Duplicate output: "+style.name,hashes.add(hash(pcm)))
                out.delete();pcm.delete()
            }
            assertEquals(before,hash(input));assertEquals(32,hashes.size)
            println("PASS Android: 32 distinct procedural genre WAV outputs")
        }finally{dir.deleteRecursively()}
    }
    @Test fun flacRoundTripAndTenBandEqualizer(){
        val dir=folder()
        try{
            val input=File(dir,"input.pcm");raw(input,12345)
            val source=File(dir,"source.wav");wav(input,source)
            val flac=File(dir,"output.flac");val pcm=File(dir,"decoded.pcm")
            source.inputStream().buffered().use{r->flac.outputStream().buffered().use{FlacExport.encode(r,it)}}
            assertEquals(12345L,decode(flac,pcm));assertArrayEquals(input.readBytes(),pcm.readBytes())
            val eq=File(dir,"eq.wav");EqRender.render(input,eq,List(10){0f});assertEquals(12345L,decode(eq,pcm))
            assertArrayEquals(input.readBytes(),pcm.readBytes())
            EqRender.render(input,eq,List(10){if(it==4)9f else 0f});assertEquals(12345L,decode(eq,pcm))
            assertFalse(input.readBytes().contentEquals(pcm.readBytes()))
            println("PASS Android: bit-exact FLAC, flat EQ identity, non-flat EQ signal change")
        }finally{dir.deleteRecursively()}
    }
    @Test fun fourAndSixStemCacheMixExportAndInvalidCache(){
        for(count in listOf(4,6)){
            val dir=File(File(c.filesDir,"stems").apply{mkdirs()},java.util.UUID.randomUUID().toString()).apply{check(mkdirs())}
            var mix:File?=null
            try{
                val frames=4410L
                repeat(count){raw(File(dir,"$it.pcm"),frames.toInt(),110.0*(it+1))}
                File(dir,"meta").writeText("$frames\n$count\n")
                val b=StemEngine.load(c,dir.name)?:error("Valid cache rejected")
                assertEquals(count,b.count);assertEquals(frames,b.frames)
                mix=StemEngine.render(c,b,FloatArray(count){if(it==3)1f else 0f})
                assertArrayEquals(File(dir,"3.pcm").readBytes(),mix.readBytes().copyOfRange(44,mix.length().toInt()))
                val bytes=ByteArrayOutputStream()
                StemZip.export(dir,frames,count,bytes)
                val names=listOf("drums","bass","other","vocals","guitar","piano")
                ZipInputStream(ByteArrayInputStream(bytes.toByteArray())).use{z->
                    repeat(count){i->assertEquals(names[i]+".wav",z.nextEntry!!.name);val wav=z.readBytes();assertEquals(44+frames*4,wav.size.toLong());assertArrayEquals(File(dir,"$i.pcm").readBytes(),wav.copyOfRange(44,wav.size));z.closeEntry()}
                    assertNull(z.nextEntry)
                }
                File(dir,"0.pcm").writeBytes(byteArrayOf(1))
                assertNull(StemEngine.load(c,dir.name))
                assertTrue(runCatching{StemZip.export(dir,frames,count,ByteArrayOutputStream())}.isFailure)
                println("PASS Android: $count cached stems, solo vocal mix, ZIP and damaged cache rejection")
            }finally{mix?.delete();dir.deleteRecursively()}
        }
    }
    @Test fun backupRoundTripAndMaliciousArchiveRollback(){
        val dir=folder()
        try{
            val original=File(dir,"input.pcm");raw(original,2205);val source=File(dir,"song.wav");wav(original,source)
            val archive=ByteArrayOutputStream()
            val metadata="""{"tracks":[{"title":"QA synthetic"}]}""".toByteArray()
            BackupCore.write(archive,metadata,listOf(BackupCore.Item("wav"){source.inputStream()}))
            val restored=BackupCore.read(ByteArrayInputStream(archive.toByteArray()),File(dir,"restore"))
            assertArrayEquals(metadata,restored.metadata);assertArrayEquals(source.readBytes(),restored.files.single().readBytes())
            val decoded=File(dir,"restored.pcm");assertEquals(2205L,decode(restored.files.single(),decoded))
            // Android 14+ can reject traversal inside ZipInputStream before application validation.
            // A syntactically safe but invalid ordinal independently exercises our own validator.
            for(entryName in listOf("audio/00.wav","../escape.wav")){
                val malicious=ByteArrayOutputStream()
                java.util.zip.ZipOutputStream(malicious).use{z->
                    for((name,data) in listOf("remix-backup-v1" to "1".toByteArray(),"library.json" to metadata,entryName to source.readBytes())){
                        z.putNextEntry(java.util.zip.ZipEntry(name));z.write(data);z.closeEntry()
                    }
                }
                val bad=File(dir,"bad")
                val rejected=runCatching{BackupCore.read(ByteArrayInputStream(malicious.toByteArray()),bad)}.exceptionOrNull()
                val appRejection=rejected is IllegalArgumentException&&rejected.message=="Недопустимая запись архива"
                val platformRejection=entryName=="../escape.wav"&&android.os.Build.VERSION.SDK_INT>=34&&rejected is java.util.zip.ZipException&&rejected.message.orEmpty().contains(entryName)
                assertTrue("Expected specific path rejection: "+rejected?.javaClass?.simpleName+": "+rejected?.message,appRejection||platformRejection)
                assertFalse(bad.exists());assertFalse(File(dir,"escape.wav").exists())
            }
            println("PASS Android: portable audio backup restore, playable file and traversal rollback")
        }finally{dir.deleteRecursively()}
    }
    @Test fun audioAnalyzerAndInvalidMedia(){
        val dir=folder()
        try{
            val input=File(dir,"input.pcm");raw(input,44100*4);val source=File(dir,"source.wav");wav(input,source)
            val report=TrackAnalyzer.report(c,FileProvider.getUriForFile(c,"app.remix.player.files",source))?:error("Analysis rejected valid audio")
            assertEquals(4.0,report.duration,.02);assertTrue(report.rms>.01)
            val waveform=WaveReader.read(c,FileProvider.getUriForFile(c,"app.remix.player.files",source))?:error("Waveform rejected valid WAV")
            assertEquals(160,waveform.size);assertTrue(waveform.all{it.isFinite()&&it in .05f.. .2f})
            println("PASS Android: actual MediaCodec waveform of four-second synthetic WAV")
            val bad=File(dir,"invalid.wav");bad.writeText("not an audio file")
            assertTrue(runCatching{decode(bad,File(dir,"bad.pcm"))}.isFailure)
            println("PASS Android: actual media analysis duration, non-silent signal, invalid audio rejected")
        }finally{dir.deleteRecursively()}
    }
}
