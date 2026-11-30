from pathlib import Path
import sys

root=Path(sys.argv[1])
p=root/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()

# QA51/52: patch 044 leaves the mini-seekbar initializer joined to the next
# now.contentDescription statement. Replace the whole sequence atomically.
old='};bar.addView(miniSeek,LinearLayout.LayoutParams(-1,dp(32)))now.contentDescription'
new='};miniSeek.minimumHeight=dp(48);bar.addView(miniSeek,LinearLayout.LayoutParams(-1,dp(48)));now.contentDescription'
assert s.count(old)==1,("mini-player statement separator",s.count(old))
s=s.replace(old,new,1)

# The mini-player title is clickable too; keep its own touch target at 48dp.
old='now.minimumHeight=0;now.textSize=14f'
new='now.minimumHeight=dp(48);now.textSize=14f'
assert s.count(old)==1,("mini-player title target",s.count(old))
s=s.replace(old,new,1)

# Keep every primary transport action at the Android 48dp minimum target.
old='transportControls=controls;bar.addView(controls);installLibraryTabs();installDrawer(nav)'
new='transportControls=controls;bar.addView(controls);transportControls.minimumHeight=dp(48);for(i in 0 until transportControls.childCount){val child=transportControls.getChildAt(i);child.minimumWidth=dp(48);child.minimumHeight=dp(48)};installLibraryTabs();installDrawer(nav)'
assert s.count(old)==1,("playback transport row",s.count(old))
s=s.replace(old,new,1)

# Keep mini-player row and artwork touch regions accessible.
old='miniCover=ImageView(this).apply{'
assert s.count(old)==1,("mini cover initializer",s.count(old))
s=s.replace(old,'compactTransport.minimumHeight=dp(48)\n        miniCover=ImageView(this).apply{',1)
old='compactTransport.addView(miniCover,LinearLayout.LayoutParams(dp(44),dp(44)).apply{marginEnd=dp(8)})'
new='compactTransport.addView(miniCover,LinearLayout.LayoutParams(dp(48),dp(48)).apply{marginEnd=dp(8)})'
assert s.count(old)==1,("mini cover target",s.count(old))
s=s.replace(old,new,1)

p.write_text(s)
print('PASS: repair mini-player Kotlin statement separator; enforce 48dp player and mini-player targets')
