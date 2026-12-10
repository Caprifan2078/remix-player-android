#!/usr/bin/env python3
"""Compile actual Activity waveform methods with deterministic host UI/worker plumbing."""
from pathlib import Path
import subprocess,sys,tempfile
base=Path(__file__).parent
src=Path(sys.argv[1])/'app/src/main/java/app/remix/player'
s=(src/'MainActivity.kt').read_text()
a=s.index('    private fun cancelWave(){');b=s.index('    private val transportIconState=',a)
methods=s[a:b]
cache='    private val waveCache=android.util.LruCache<String,FloatArray>(64)\n'
header='''package app.remix.player
import android.content.Context
import android.net.Uri
class ActualWaveUi(val applicationContext:Context){
    private var screen="Плеер";private var uiStarted=true;private val isDestroyed=false;private var stemBusy=false
    private var track=Track("content://test/song");private fun current()=track
    private val controller=Controller(MediaItem(track.uri))
    private lateinit var seek:WaveSeekBar
    init{seek=WaveSeekBar()}
    private val waveDecodeGate=WaveDecodeGate()
    private val waveIo=TestExecutor()
    private var waveJob:java.util.concurrent.Future<*>?=null
    private var waveKey:String?=null
    private var waveEpoch=0L
    private var waveRetryUri:String?=null
    private var waveFailures=0
    private var waveRetryAt=0L
    private var waveReadingCacheOnly=false
    private var waveDeferredUri:String?=null
    private fun updateTransportLayout(){}
    private val uiTasks=java.util.ArrayDeque<()->Unit>()
    private fun runOnUiThread(task:()->Unit){uiTasks.add(task)}
    fun drainUi(){while(uiTasks.isNotEmpty())uiTasks.removeFirst()()}
    fun drain(){waveIo.drain();drainUi()}
    fun open(){screen="Плеер";syncWave()}
    fun close(){screen="Музыка";syncWave()}
    fun tick(){syncWave()}
    fun peaks()=seek.peaks
    fun isWorker()=waveIo.worker
    fun busy(value:Boolean){stemBusy=value;syncWave()}
    fun song(uri:String){track=Track(uri);controller.currentMediaItem=MediaItem(uri);syncWave()}
'''
# Existing Uri fixture has only a constructor. Add the same parse entry point used by Activity.
with tempfile.TemporaryDirectory() as td:
    d=Path(td)
    (d/'ActualWaveUi.kt').write_text(header+(cache if cache in s else '')+methods+'}\n')
    (d/'Uri.kt').write_text('package android.net\nclass Uri(private val value:String){override fun toString()=value;companion object{fun parse(value:String)=Uri(value)}}\n')
    fixtures=base.parent/'qa-wave-cache-race'
    files=[d/'ActualWaveUi.kt',d/'Uri.kt',src/'WaveBins.kt',src/'WaveDiskCache.kt',*map(lambda n:fixtures/n,['Context.kt','Provider.kt','WaveReader.kt']),*map(lambda n:base/n,['UiCacheTest.kt','Os.kt','Lru.kt'])]
    subprocess.run(['kotlinc',*map(str,files),'-include-runtime','-d',str(d/'test.jar')],check=True)
    subprocess.run(['java','-jar',str(d/'test.jar')],check=True)
