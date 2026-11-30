from pathlib import Path
import re,sys

root=Path(sys.argv[1])
p=root/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()

# QA51/52 mini-player update code reads the title view from multiple methods.
# Promote the render-local view to a MainActivity field instead of duplicating UI state.
anchor='    private lateinit var miniCover:ImageView'
assert s.count(anchor)==1,("mini-player field anchor",s.count(anchor))
assert 'private lateinit var now:TextView' not in s
s,n=re.subn(r'\\bval\\s+now\\s*=', 'now=', s, count=1)
assert n==1,("expected exactly one render-local now title view",n)
s=s.replace(anchor,'    private lateinit var now:TextView\n'+anchor,1)

# Android accessibility target: all mini-player interactive controls get at least 48dp.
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
print('PASS: promote mini-player title view to activity state; enforce 48dp row, artwork and seek targets')
