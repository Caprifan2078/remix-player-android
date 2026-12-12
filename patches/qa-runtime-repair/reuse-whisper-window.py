from pathlib import Path
import sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player'
def edit(p,old,new):
 s=p.read_text();assert s.count(old)==1,(str(p),old[:100],s.count(old));p.write_text(s.replace(old,new))
p=src/'VocalConditioning.kt'
edit(p,'fun prepareWhisper(block:FloatArray,n:Int):FloatArray? {','fun prepareWhisper(block:FloatArray,n:Int,reuseFull:Boolean=false):FloatArray? {')
edit(p,'''        val result=block.copyOf(n)
        if(gain>1.0)for(i in result.indices){''','''        // Safe only for a complete window with no gain: the synchronous JNI
        // bridge copies its input before inference and does not mutate this array.
        if(reuseFull&&n==block.size&&gain==1.0){
            check(!Thread.currentThread().isInterrupted){"Отменено"}
            return block
        }
        val result=block.copyOf(n)
        if(gain>1.0)for(i in result.indices){''')
p=src/'WhisperLocal.kt'
edit(p,'VocalConditioning.prepareWhisper(block,n)','VocalConditioning.prepareWhisper(block,n,reuseFull=true)')
# Guard the native ownership contract instead of relying on an undocumented assumption.
bridge=root/'native/whisper/bridge.cpp'
native=bridge.read_text()
assert 'GetFloatArrayRegion(pcm,0,n,data.data())' in native and 'whisper_full(ctx,p,data.data(),n)' in native
print('PASS: full unchanged Whisper window can be reused before synchronous JNI copy')
