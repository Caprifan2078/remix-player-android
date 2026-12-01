from pathlib import Path
import sys

root=Path(sys.argv[1])
p=root/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()

# QA51/52: patch 044 leaves the mini-seekbar initializer joined to the next
# now.contentDescription statement. Replace the whole sequence atomically.
old='};bar.addView(miniSeek,LinearLayout.LayoutParams(-1,dp(32)))now.contentDescription'
new='};miniSeek.minimumHeight=dp(48);miniTimeline=row();miniTimeline.gravity=Gravity.CENTER_VERTICAL;miniElapsed=label("0:00",11,muted);miniDuration=label("—",11,muted);miniTimeline.addView(miniElapsed);miniTimeline.addView(miniSeek,LinearLayout.LayoutParams(0,dp(48),1f));miniTimeline.addView(miniDuration);bar.addView(miniTimeline);miniInfo.contentDescription'
assert s.count(old)==1,("mini-player statement separator",s.count(old))
s=s.replace(old,new,1)

# One accessible title+artist target, rather than a 48dp title plus a separate tiny artist target.
old='now.minimumHeight=0;now.textSize=14f'
new='now.minimumHeight=0;now.minHeight=0;now.textSize=14f;now.setPadding(0,0,0,0);now.setSingleLine(false);now.maxLines=2;now.ellipsize=android.text.TextUtils.TruncateAt.END;now.importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO'
assert s.count(old)==1,("mini-player title target",s.count(old))
s=s.replace(old,new,1)

# Move the original navigation listener onto the entire metadata region.
old='now.setOnClickListener'
assert s.count(old)==1,("mini-player navigation listener",s.count(old))
s=s.replace(old,'miniInfo.setOnClickListener',1)

# Keep every primary transport action at the Android 48dp minimum target.
old='transportControls=controls;bar.addView(controls);installLibraryTabs();installDrawer(nav)'
new='transportControls=controls;transportUiGate.reset();transportIconState.clear();bar.addView(controls);transportControls.minimumHeight=dp(48);for(i in 0 until transportControls.childCount){val child=transportControls.getChildAt(i);child.minimumWidth=dp(48);child.minimumHeight=dp(48)};installLibraryTabs();installDrawer(nav)'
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

# Give titles space on narrow windows; keep transport and seek on two existing rows.
old='compactTransport.addView(iconButton(R.drawable.remix_previous,"Предыдущая композиция"){stopPreview();controller?.seekToPrevious()});compactTransport.addView(compactPlay);compactTransport.addView(iconButton(R.drawable.remix_next,"Следующая композиция"){stopPreview();controller?.seekToNext()})'
new='''val miniPrevious=iconButton(R.drawable.remix_previous,"Предыдущая композиция"){stopPreview();controller?.seekToPrevious()}
        val miniNext=iconButton(R.drawable.remix_next,"Следующая композиция"){stopPreview();controller?.seekToNext()}
        compactPlay.background=rounded(accent,24);compactPlay.setTextColor(bg)
        val config=resources.configuration
        val split=config.screenWidthDp<350||(config.fontScale>1.25f&&config.screenWidthDp<420)
        if(split){
            compactTransport.addView(compactPlay)
            miniTimeline.addView(miniPrevious,0,LinearLayout.LayoutParams(dp(48),dp(48)))
            miniTimeline.addView(miniNext,LinearLayout.LayoutParams(dp(48),dp(48)))
        }else{
            compactTransport.addView(miniPrevious);compactTransport.addView(compactPlay);compactTransport.addView(miniNext)
        }'''
assert s.count(old)==1,("adaptive transport control layout",s.count(old))
s=s.replace(old,new,1)

# Use the same compact layout styling on every non-player screen, including lyrics.
old='if(mode!=transportMode){transportMode=mode;bar.background=if(full)rounded(Color.TRANSPARENT,0) else rounded(surface,16);bar.setPadding(dp(if(full)4 else 10),dp(2),dp(if(full)4 else 10),dp(4))}'
new='if(mode!=transportMode){transportMode=mode;bar.background=if(player)rounded(Color.TRANSPARENT,0) else rounded(surface,18);bar.setPadding(dp(if(player)4 else 10),dp(if(player)2 else 4),dp(if(player)4 else 10),dp(0))}'
assert s.count(old)==1,("consistent compact transport style",s.count(old))
s=s.replace(old,new,1)

p.write_text(s)
print('PASS: repair mini-player Kotlin statement separator; enforce 48dp player and mini-player targets')
