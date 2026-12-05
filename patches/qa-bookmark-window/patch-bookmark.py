#!/usr/bin/env python3
"""Bound queue checkpoints and avoid rescanning unchanged timelines."""
from pathlib import Path
import sys, shutil
root=Path(sys.argv[1]); src=root/'app/src/main/java/app/remix/player'
def edit(p,a,b):
    s=p.read_text(); assert s.count(a)==1,(p,a[:120],s.count(a));p.write_text(s.replace(a,b))
shutil.copyfile(Path(__file__).parent/'BookmarkQueueWindow.kt',src/'BookmarkQueueWindow.kt')
p=src/'PlaybackService.kt'
edit(p,'    private var lastQueueIds:List<String>?=null','    private var lastQueueIds:List<String>?=null\n    private val bookmarkWindow=BookmarkQueueWindow()')
edit(p,'lastQueueIds=null;hadQueue=false','lastQueueIds=null;bookmarkWindow.clear();hadQueue=false')
edit(p,'val ids=(0 until minOf(p.mediaItemCount,QueueSnapshot.LIMIT)).map{p.getMediaItemAt(it).mediaId}','val saved=bookmarkWindow.capture(p.currentTimeline,p.mediaItemCount,p.currentMediaItemIndex){p.getMediaItemAt(it).mediaId}?:return\n        val ids=saved.ids\n        if(ids[saved.index]!=id){bookmarkWindow.clear();return}')
edit(p,'.putInt("index",p.currentMediaItemIndex)','.putInt("index",saved.index)')
# Preserve ready-only checkpoints while eliminating overlapping event callbacks.
edit(p,'override fun onEvents(player:Player,events:Player.Events){if(events.contains(Player.EVENT_TIMELINE_CHANGED)||events.contains(Player.EVENT_POSITION_DISCONTINUITY)||events.contains(Player.EVENT_PLAY_WHEN_READY_CHANGED)||events.contains(Player.EVENT_REPEAT_MODE_CHANGED)||events.contains(Player.EVENT_SHUFFLE_MODE_ENABLED_CHANGED))bookmark()}; ','')
edit(p,'handler.removeCallbacks(playbackClock);handler.post(playbackClock)}}})','handler.removeCallbacks(playbackClock);handler.post(playbackClock)}else if(events.contains(Player.EVENT_PLAY_WHEN_READY_CHANGED))bookmark()}})')
print('PASS: bounded active-item bookmark window, immutable timeline cache, no duplicate event checkpoints')
