#!/usr/bin/env bash
set -euo pipefail
root="$1"; src="$root/app/src/main/java/app/remix/player"; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
# Minimal platform doubles only for the JVM cache test; Android UI is tested separately.
cat > "$tmp/Uri.kt" <<'KT'
package android.net
data class Uri(val value:String){override fun toString()=value}
KT
cat > "$tmp/Provider.kt" <<'KT'
package android.provider
object DocumentsContract {object Document {const val COLUMN_LAST_MODIFIED="last_modified"}}
object MediaStore {object MediaColumns {const val DATE_MODIFIED="date_modified"}}
KT
cat > "$tmp/Context.kt" <<'KT'
package android.content
import java.io.File
import android.net.Uri
class Cursor(val size:Long,val modified:Long):AutoCloseable{fun moveToFirst()=true;fun isNull(i:Int)=false;fun getLong(i:Int)=if(i==0)size else modified;override fun close(){}}
class Resolver {var size=1000L;var modified=100L;var available=true;fun query(u:Uri,p:Array<String>,a:String?,b:Array<String>?,c:String?)=if(available)Cursor(size,modified)else null}
class Context(val cacheDir:File,val contentResolver:Resolver=Resolver())
KT
cat > "$tmp/WaveTest.kt" <<'KT'
package app.remix.player
import android.content.Context
import android.net.Uri
internal object WaveReader {var calls=0;fun read(c:Context,u:Uri,onPreview:((FloatArray,Int)->Unit)?):FloatArray {calls++;return FloatArray(160){.5f}}}
fun main(){val dir=kotlin.io.path.createTempDirectory("wave-test-").toFile();try{val c=Context(dir);val a=Uri("content://fixture/a");val b=Uri("content://fixture/b")
check(WaveDiskCache.readOrDecode(c,a,allowDecode=false)==null&&WaveReader.calls==0)
check(WaveDiskCache.readOrDecode(c,a)?.all{it==.5f}==true&&WaveReader.calls==1)
check(WaveDiskCache.readOrDecode(c,b,allowDecode=false)==null&&WaveReader.calls==1)
check(WaveDiskCache.readOrDecode(c,a,allowDecode=false)?.all{it==.5f}==true&&WaveReader.calls==1)
c.contentResolver.modified++;check(WaveDiskCache.readOrDecode(c,a,allowDecode=false)==null&&WaveReader.calls==1)
c.contentResolver.available=false;check(WaveDiskCache.readOrDecode(c,a,allowDecode=false)==null&&WaveReader.calls==1)
c.contentResolver.available=true;check(WaveDiskCache.readOrDecode(c,a)?.all{it==.5f}==true&&WaveReader.calls==2)
val cache=dir.resolve("wave-v1").listFiles()!!;cache.forEach{it.writeBytes(byteArrayOf(1,2,3))};check(WaveDiskCache.readOrDecode(c,a,allowDecode=false)==null&&WaveReader.calls==2)
println("PASS cache hit, miss, changed provider stamp, unavailable stamp, corrupt cache; no decoding in cache-only mode")
}finally{dir.deleteRecursively()}}
KT
kotlinc "$tmp"/*.kt "$src/WaveDiskCache.kt" -include-runtime -d "$tmp/test.jar"
java -jar "$tmp/test.jar"
python3 - "$src" <<'PY'
from pathlib import Path
import sys
a=(Path(sys.argv[1])/'MainActivity.kt').read_text()
prepare=a.split('    private fun prepareSubtitleModel(',1)[1].split('    private fun findLyricsForTrack(',1)[0]
assert 'WhisperLocal.stageDownload(this,best)' in prepare
assert 'WhisperLocal.downloadStatus(this,best)' not in prepare
assert 'if(stageOnly==best||now.lowMemory||now.availMem<best.minFreeRam)false' in prepare
assert 'Скачать без запуска' in prepare
wave=a.split('    private fun syncWave()',1)[1].split('    private val transportIconState',1)[0]
assert 'allowDecode=!cacheOnly' in wave and 'waveDeferredUri==t.uri' in wave
print('PASS staged subtitle and cache-only wave bindings')
PY
