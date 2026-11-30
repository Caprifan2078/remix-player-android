from pathlib import Path
import sys

root=Path(sys.argv[1])
p=root/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()

# QA51/52: patch 044 replaced the mini-seekbar initializer but consumed the
# separator before the existing now.contentDescription statement.
old='LinearLayout.LayoutParams(-1,dp(48)))now.contentDescription'
new='LinearLayout.LayoutParams(-1,dp(48)));now.contentDescription'
assert s.count(old)==1,("mini-player statement separator",s.count(old))
s=s.replace(old,new,1)

# Keep every primary transport action at the Android 48dp minimum target.
old='transportControls=controls;bar.addView(controls);installLibraryTabs();installDrawer(nav)'
new='transportControls=controls;bar.addView(controls);transportControls.minimumHeight=dp(48);for(i in 0 until transportControls.childCount){val child=transportControls.getChildAt(i);child.minimumWidth=dp(48);child.minimumHeight=dp(48)};installLibraryTabs();installDrawer(nav)'
assert s.count(old)==1,("playback transport row",s.count(old))
s=s.replace(old,new,1)

# Keep mini-player row, artwork and seekbar touch regions accessible.
old='miniCover=ImageView(this).apply{'
assert s.count(old)==1,("mini cover initializer",s.count(old))
s=s.replace(old,'compactTransport.minimumHeight=dp(48)\n        miniCover=ImageView(this).apply{',1)
old='compactTransport.addView(miniCover,LinearLayout.LayoutParams(dp(44),dp(44)).apply{marginEnd=dp(8)})'
new='compactTransport.addView(miniCover,LinearLayout.LayoutParams(dp(48),dp(48)).apply{marginEnd=dp(8)})'
assert s.count(old)==1,("mini cover target",s.count(old))
s=s.replace(old,new,1)
old='};bar.addView(miniSeek,LinearLayout.LayoutParams(-1,dp(32)))'
new='};miniSeek.minimumHeight=dp(48);bar.addView(miniSeek,LinearLayout.LayoutParams(-1,dp(48)))'
assert s.count(old)==1,("mini seek target",s.count(old))
s=s.replace(old,new,1)

p.write_text(s)
print('PASS: repair mini-player Kotlin statement separator; enforce 48dp player and mini-player targets')
