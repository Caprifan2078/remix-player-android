#!/usr/bin/env python3
"""Compile the actual LiveOverlap.handoff with deterministic player boundaries."""
from pathlib import Path
import subprocess,sys,tempfile
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
base=Path(__file__).parent
s=(src/'LiveOverlap.kt').read_text();a=s.index('    private fun handoff(){');b=s.index('    /** true means',a)
header='''package app.remix.player
class ActualHandoff(private val preview:FakePreview?){
    val main=FakeMain();var aborted=false;var handing=false;private var handoffAt=0L;private var blendSince=0L;private var resynced=false;private var internalSeek=false;private var handoffTarget=-1L
    private val fromId="out";private val toId="in";private val to=1;private val heardIntro=HeardIntro()
    private fun queueMatches()=true
    private fun debug(message:String){}
    private fun abort(reject:Boolean){aborted=true;handing=false;main.volume=1f}
    fun note(ms:Long){heardIntro.note(fromId,toId,ms,.8f,true)}
    fun run(){handoff()}
'''
with tempfile.TemporaryDirectory() as td:
    d=Path(td);(d/'Actual.kt').write_text(header+s[a:b]+'}\n')
    subprocess.run(['kotlinc',str(d/'Actual.kt'),str(src/'HandoffGuard.kt'),str(src/'OverlapCore.kt'),str(base/'InitialHandoffTest.kt'),'-include-runtime','-d',str(d/'test.jar')],check=True)
    subprocess.run(['java','-jar',str(d/'test.jar')],check=True)
