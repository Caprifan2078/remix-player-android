#!/usr/bin/env python3
"""Conservative waveform integrity and palette-aware rendering."""
from pathlib import Path
import sys
root=Path(sys.argv[1]); src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text(); assert s.count(a)==1,(p,a,s.count(a));p.write_text(s.replace(a,b))
p=src/'WaveBins.kt'
edit(p,'private val coverage=LongArray(bins)','private val coverage=LongArray(bins)\n    private val invalid=BooleanArray(bins)')
edit(p,'if(v.isFinite()&&v>peak)peak=v.coerceAtMost(1f)','if(!v.isFinite())invalid[index]=true else if(v>peak)peak=v.coerceAtMost(1f)')
edit(p,'return stop>start&&coverage[i]==stop-start','return !invalid[i]&&stop>start&&coverage[i]==stop-start')
edit(p,'            var peak=peaks[index]','            // Repeated timestamps may carry different PCM. Never certify ambiguous bins.\n            if(frame<end)invalid[index]=true\n            var peak=peaks[index]')
# Older cache entries cannot establish that all decoder samples were finite.
edit(src/'WaveDiskCache.kt','private const val VERSION=2','private const val VERSION=4')
p=src/'WaveSeekBar.kt'
edit(p,'class WaveSeekBar(context:Context):AppCompatSeekBar(context)','class WaveSeekBar(context:Context,private val palette:AppPalette=AppPalette.default):AppCompatSeekBar(context)')
s=p.read_text();assert s.count('0xff70677e.toInt()')==2;assert s.count('0xffc0b0ff.toInt()')==3
s=s.replace('0xff70677e.toInt()','palette.future').replace('0xffc0b0ff.toInt()','palette.accent');p.write_text(s)
edit(p,'paint.color=0xffe8dfff.toInt()\n        canvas.drawCircle(x,y,5*density,paint)','paint.color=palette.bg\n        canvas.drawCircle(x,y,6*density,paint)\n        paint.color=palette.accent\n        canvas.drawCircle(x,y,5*density,paint)')
edit(src/'MainActivity.kt','seek=WaveSeekBar(this);seek.max=1000;','seek=WaveSeekBar(this,uiPalette);seek.max=1000;')
p=root/'app/src/androidTest/java/app/remix/player/PlaybackInstrumentedTest.kt'
edit(p,'    @Test fun waveformGeometryIsReusedDuringPlayback(){',r'''    @Test fun waveformUsesEveryApplicationPalette(){
        val inst=androidx.test.platform.app.InstrumentationRegistry.getInstrumentation()
        inst.runOnMainSync{
            val width=600;val height=96
            val bitmap=android.graphics.Bitmap.createBitmap(width,height*AppPalette.all.size,android.graphics.Bitmap.Config.ARGB_8888)
            val canvas=android.graphics.Canvas(bitmap)
            try{
                for((index,palette) in AppPalette.all.withIndex()){
                    val view=WaveSeekBar(inst.targetContext,palette)
                    view.max=1000;view.progress=500
                    view.measure(android.view.View.MeasureSpec.makeMeasureSpec(width,android.view.View.MeasureSpec.EXACTLY),android.view.View.MeasureSpec.makeMeasureSpec(height,android.view.View.MeasureSpec.EXACTLY))
                    view.layout(0,0,width,height)
                    val y=index*height+height/2
                    canvas.save();canvas.translate(0f,(index*height).toFloat());canvas.clipRect(0,0,width,height);canvas.drawColor(palette.bg)
                    view.draw(canvas);canvas.restore()
                    org.junit.Assert.assertEquals(palette.accent,bitmap.getPixel(width/4,y))
                    org.junit.Assert.assertEquals(palette.future,bitmap.getPixel(width*3/4,y))
                    org.junit.Assert.assertEquals(palette.accent,bitmap.getPixel(width/2,y))
                }
                java.io.File(inst.targetContext.filesDir,"qa-wave-palettes.png").outputStream().use{
                    org.junit.Assert.assertTrue(bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG,100,it))
                }
            }finally{bitmap.recycle()}
        }
    }
    @Test fun waveformGeometryIsReusedDuringPlayback(){''')
print('PASS: invalid PCM cannot be certified, waveform cache v4, palette-aware progress and Android pixel test')
