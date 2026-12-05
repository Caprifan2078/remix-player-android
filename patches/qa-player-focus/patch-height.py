#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:100],s.count(a));p.write_text(s.replace(a,b))
p=src/'PlayerUiSafety.kt'
edit(p,'    /** A power-of-two sample factor', '''    /** Constrain the actual unscrolled Play center, not just the artwork ratio.
     * centerWithoutArtwork is relative to the window and excludes artwork height.
     * On very small screens preserve the existing minimum and scroll fallback. */
    fun artworkForTransport(preferred:Int,viewport:Int,reserved:Long,minimum:Int,windowHeight:Int,centerWithoutArtwork:Long):Int {
        val base=playerArtworkSide(preferred,viewport,reserved,minimum)
        if(windowHeight<=0||viewport<=0||centerWithoutArtwork<0)return base
        val ceiling=windowHeight.toLong()*82/100
        return (ceiling-centerWithoutArtwork).coerceIn(minimum.toLong(),base.toLong()).toInt()
    }
    /** A power-of-two sample factor''')
p=src/'MainActivity.kt'
edit(p,'''            if(screen!="Плеер"||image.parent!==body||mainScroll.height<=0||
                header.height<=0||meta.height<=0||tools.height<=0||bar.height<=0)return''','''            if(screen!="Плеер"||image.parent!==body||bar.parent!==body||mainScroll.height<=0||
                header.height<=0||meta.height<=0||tools.height<=0||bar.height<=0||image.height<=0||play.height<=0||!play.isShown)return''')
edit(p,'''            val target=PlayerUiSafety.playerArtworkSide(side,viewport,reserved+dp(40),dp(100).coerceAtLeast(1))''','''            val decor=window.decorView
            val origin=IntArray(2);val center=IntArray(2)
            decor.getLocationOnScreen(origin);play.getLocationOnScreen(center)
            val withoutArtwork=center[1].toLong()+play.height/2+mainScroll.scrollY-origin[1]-image.height
            val target=PlayerUiSafety.artworkForTransport(side,viewport,reserved+dp(40),dp(100).coerceAtLeast(1),decor.height,withoutArtwork)''')
edit(p,'''        val viewportListener=View.OnLayoutChangeListener{_,_,_,_,_,_,_,_,_->image.post{fitArtwork()}}
        mainScroll.addOnLayoutChangeListener(viewportListener)''','''        val fit=Runnable{fitArtwork()}
        val viewportListener=View.OnLayoutChangeListener{_,_,_,_,_,_,_,_,_->image.removeCallbacks(fit);image.post(fit)}
        val decor=window.decorView
        decor.addOnLayoutChangeListener(viewportListener)
        play.addOnLayoutChangeListener(viewportListener)
        mainScroll.addOnLayoutChangeListener(viewportListener)''')
edit(p,'''                mainScroll.removeOnLayoutChangeListener(viewportListener)
                header.removeOnLayoutChangeListener(viewportListener)''','''                image.removeCallbacks(fit)
                decor.removeOnLayoutChangeListener(viewportListener)
                play.removeOnLayoutChangeListener(viewportListener)
                mainScroll.removeOnLayoutChangeListener(viewportListener)
                header.removeOnLayoutChangeListener(viewportListener)''')
edit(p,'''        image.post{fitArtwork()}
    }''','''        image.post(fit)
    }''')
print('PASS: coordinate-aware artwork budget, original ordering, coalesced re-layout and cleanup')
