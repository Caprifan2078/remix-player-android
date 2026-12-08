"""Replay the comparison dialog's production click binding without an Android runtime."""
from pathlib import Path
import subprocess
import sys
import tempfile

activity = Path(sys.argv[1]) / 'app/src/main/java/app/remix/player/MainActivity.kt'
method = activity.read_text().split('private fun compareQuality(t:Track){',1)[1].split('private fun compactTrackMenu',1)[0]
capture = method.split('val ranked=',1)[0]
callback = method.split('.setItems(labels)',1)[1].split('.setNegativeButton',1)[0]
harness = '''
data class Track(val uri:String, var group:String)
data class Target(val mixer:Boolean, val uri:String, val generation:Int)
fun main() {
    val t=Track("original","G")
    val remix=Track("remix","G")
    val other=Track("other","H")
    val sibling=Track("sibling","G")
    val ranked=listOf(remix to 90)
    val libraryIndex=mutableMapOf(t.uri to t,remix.uri to remix)
    var active:Track?=t
    var epoch=4
    var mixer=false
    var event=""
    fun current()=active
    fun currentSeekTarget()=active?.let{Target(mixer,it.uri,epoch)}
    fun toast(message:String){event="stale"}
    fun start(track:Track){event="start "+track.uri}
    fun switchVersion(from:Track,to:Track){event="switch "+from.uri+" "+to.uri}
    fun open(): (Any?,Int)->Unit {
        CAPTURE
        return CALLBACK
    }
    fun verify(name:String,expected:String,change:()->Unit){
        active=t;epoch=4;mixer=false;t.group="G";remix.group="G"
        libraryIndex[t.uri]=t;libraryIndex[remix.uri]=remix;event=""
        val click=open();change();click(null,0)
        check(event==expected){"$name: expected $expected, got $event"}
    }
    verify("unrelated song","stale"){active=other;epoch++}
    verify("sibling already selected","stale"){active=sibling;epoch++}
    verify("away and back","stale"){epoch+=2}
    verify("mixer started","stale"){mixer=true}
    verify("source regrouped","stale"){t.group="H"}
    verify("destination regrouped","stale"){remix.group="H"}
    verify("destination removed","stale"){libraryIndex.remove(remix.uri)}
    verify("playback stopped","stale"){active=null}
    verify("current comparison","switch original remix"){}
    println("PASS: 9 version-dialog playback scenarios")
}
'''.replace('CAPTURE',capture).replace('CALLBACK',callback)
with tempfile.TemporaryDirectory() as tmp:
    source = Path(tmp)/'VersionDialog.kt'
    jar = Path(tmp)/'test.jar'
    source.write_text(harness)
    subprocess.run(['kotlinc',str(source),'-include-runtime','-d',str(jar)],check=True)
    subprocess.run(['java','-jar',str(jar)],check=True)
