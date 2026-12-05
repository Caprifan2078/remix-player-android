#!/usr/bin/env python3
"""Keep the shared transport in the natural player flow above optional actions."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:100],s.count(a));p.write_text(s.replace(a,b))
p=src/'MainActivity.kt'
edit(p,'private fun render(){storageStatsTask?.cancel(true);storageStatsTask=null;restoreLibraryPane();if(!::body.isInitialized)return;bar.visibility=View.VISIBLE;', '''private fun restoreFixedTransport(){
        if(bar.parent===body){
            body.removeView(bar)
            // Return the same transport to the mini-player slot, not a duplicate.
            val slot=root.indexOfChild(libraryTabs)
            root.addView(bar,if(slot>=0)slot else root.childCount,LinearLayout.LayoutParams(-1,-2))
        }
    }
    private fun render(){storageStatsTask?.cancel(true);storageStatsTask=null;restoreLibraryPane();if(!::body.isInitialized)return;restoreFixedTransport();bar.visibility=View.VISIBLE;''')
edit(p,'''        });body.addView(meta)
        val tools=row()''','''        });body.addView(meta)
        // Main controls belong next to the song, before optional shortcuts.
        (bar.parent as? ViewGroup)?.removeView(bar)
        body.addView(bar,LinearLayout.LayoutParams(-1,-2))
        val tools=row()''')
edit(p,'''        // The viewport excludes the fixed playback controls and work progress.
        // Re-evaluate only after real layout changes; never rebuild artwork.''','''        // The full transport now shares the scroll viewport with artwork.
        // Reserve its measured height before sizing artwork; leave a natural
        // scroll fallback for large fonts and unusually small displays.''')
edit(p,'''                header.height<=0||meta.height<=0||tools.height<=0)return''','''                header.height<=0||meta.height<=0||tools.height<=0||bar.height<=0)return''')
edit(p,'''            val reserved=header.height.toLong()+meta.height+tools.height+body.paddingTop+body.paddingBottom+
                lp.topMargin+lp.bottomMargin
            val target=PlayerUiSafety.artworkSide(side,viewport,reserved,dp(100).coerceAtLeast(1))''','''            val reserved=header.height.toLong()+meta.height+bar.height+tools.height+body.paddingTop+body.paddingBottom+
                lp.topMargin+lp.bottomMargin
            val target=PlayerUiSafety.playerArtworkSide(side,viewport,reserved,dp(100).coerceAtLeast(1))''')
edit(p,'''        tools.addOnLayoutChangeListener(viewportListener)
        image.addOnAttachStateChangeListener''','''        tools.addOnLayoutChangeListener(viewportListener)
        bar.addOnLayoutChangeListener(viewportListener)
        image.addOnAttachStateChangeListener''')
edit(p,'''                tools.removeOnLayoutChangeListener(viewportListener)
                v.removeOnAttachStateChangeListener(this)''','''                tools.removeOnLayoutChangeListener(viewportListener)
                bar.removeOnLayoutChangeListener(viewportListener)
                v.removeOnAttachStateChangeListener(this)''')
p=src/'PlayerUiSafety.kt'
edit(p,'    /** A power-of-two sample factor', '''    /** Artwork may fill at most 40% of the full viewport so the primary
     * transport is not pushed toward the navigation bar on tall displays. */
    fun playerArtworkSide(preferred:Int,viewport:Int,reserved:Long,minimum:Int):Int {
        require(minimum>0&&preferred>=minimum&&reserved>=0)
        if(viewport<=0)return preferred
        val cap=(viewport.toLong()*2/5).coerceIn(minimum.toLong(),preferred.toLong()).toInt()
        return artworkSide(cap,viewport,reserved,minimum)
    }
    /** A power-of-two sample factor''')
print('PASS: shared primary transport placed before optional actions; bounded artwork and fixed mini-player restoration')
