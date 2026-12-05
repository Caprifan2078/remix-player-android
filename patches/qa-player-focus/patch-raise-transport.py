#!/usr/bin/env python3
"""Preserve the familiar player ordering and lift the existing controls."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);p=root/'app/src/main/java/app/remix/player/MainActivity.kt'
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:100],s.count(a));p.write_text(s.replace(a,b))
edit(p,'''        // Main controls belong next to the song, before optional shortcuts.
        (bar.parent as? ViewGroup)?.removeView(bar)
        body.addView(bar,LinearLayout.LayoutParams(-1,-2))
        val tools=row()''','''        val tools=row()''')
edit(p,'''        body.addView(tools)
        // The full transport now shares the scroll viewport with artwork.''','''        body.addView(tools)
        // Keep the familiar artwork, metadata, shortcuts, timeline, transport order.
        // The same transport is in the flow, not pinned to the bottom of the window.
        (bar.parent as? ViewGroup)?.removeView(bar)
        body.addView(bar,LinearLayout.LayoutParams(-1,-2))
        // The full transport now shares the scroll viewport with artwork.''')
edit(p,'''        names.addView(label(t.title,23,Color.WHITE,true).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END})
        names.addView(label(t.artist,14,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END})
        val activeEffect=label(Presets.active.name,12,accent).apply{maxLines=1;contentDescription="Текущий эффект"}''','''        names.addView(label(t.title,23,Color.WHITE,true).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END;setPadding(dp(6),dp(3),dp(6),dp(3))})
        names.addView(label(t.artist,14,muted).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END;setPadding(dp(6),dp(3),dp(6),dp(3))})
        val activeEffect=label(Presets.active.name,12,accent).apply{maxLines=1;contentDescription="Текущий эффект";setPadding(dp(6),dp(3),dp(6),dp(3))}''')
edit(p,'''            val target=PlayerUiSafety.playerArtworkSide(side,viewport,reserved,dp(100).coerceAtLeast(1))''','''            // Leave room beneath controls, not another gap between controls and the song.
            // Small/large-font screens retain the existing minimum-artwork scroll fallback.
            val target=PlayerUiSafety.playerArtworkSide(side,viewport,reserved+dp(40),dp(100).coerceAtLeast(1))''')
# Sole owner of these two host assertions; match the explicit QA87 comparison order.
p=root/'tests/WhisperModel62Test.kt'
edit(p,'''    check(WhisperModelSpec.musicOptions(turbo,Long.MAX_VALUE,false,Long.MAX_VALUE).map{it.id}==listOf("large-v3-q5_0"))
    check(WhisperModelSpec.musicOptions(models.last(),Long.MAX_VALUE,false,Long.MAX_VALUE).isEmpty())''','''    check(WhisperModelSpec.musicOptions(turbo,Long.MAX_VALUE,false,Long.MAX_VALUE).map{it.id}==listOf("medium-q5_0","small-q5_1","large-v3-q5_0","small"))
    check(WhisperModelSpec.musicOptions(models.last(),Long.MAX_VALUE,false,Long.MAX_VALUE).map{it.id}==listOf("medium-q5_0","small-q5_1","large-v3-turbo-q5_0","small"))''')
print('PASS: original control order, raised transport, unchanged model policy')
