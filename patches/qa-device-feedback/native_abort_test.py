from pathlib import Path
import sys, subprocess, tempfile, shutil
p=Path(sys.argv[1])/'native/whisper/bridge.cpp';s=p.read_text()
a=s.index('struct AbortState');b=s.index('// Group byte-level tokens',a)
callback=s[a:b]
assert 'p.abort_callback=abort_whisper' in s and 'p.abort_callback_user_data=&abort' in s
java='''public class AbortHarness {
 static {System.loadLibrary("abort_test");}
 static native boolean poll(Thread t, boolean worker);
 public static void main(String[] args) throws Exception {
  for(int i=0;i<100;i++){
   Thread t=Thread.currentThread(); if(poll(t,false)||poll(t,true))throw new AssertionError("false cancellation");
   t.interrupt(); if(!poll(t,false)||!poll(t,true)||!t.isInterrupted())throw new AssertionError("lost cancellation");
   Thread.interrupted();
  }
  System.out.println("PASS 400 real JNI callback polls, attached and native worker threads");
 }
}'''
cpp='''#include <jni.h>
#include <thread>
'''+callback+'''extern "C" JNIEXPORT jboolean JNICALL Java_AbortHarness_poll(JNIEnv* e,jclass,jobject t,jboolean worker){
 JavaVM* vm=nullptr;e->GetJavaVM(&vm);jobject g=e->NewGlobalRef(t);
 auto id=e->GetMethodID(e->GetObjectClass(t),"isInterrupted","()Z");AbortState state{vm,g,id};
 bool stop=false;if(worker){std::thread th([&]{stop=abort_whisper(&state);});th.join();}else stop=abort_whisper(&state);
 e->DeleteGlobalRef(g);return stop?JNI_TRUE:JNI_FALSE;
}'''
with tempfile.TemporaryDirectory() as d:
 d=Path(d);(d/'AbortHarness.java').write_text(java);(d/'test.cpp').write_text(cpp)
 jdk=Path(shutil.which('javac')).resolve().parent.parent
 subprocess.run(['g++','-std=c++17','-pthread','-fPIC','-shared','-Wall','-Wextra','-Werror','-I'+str(jdk/'include'),'-I'+str(jdk/'include/linux'),str(d/'test.cpp'),'-o',str(d/'libabort_test.so')],check=True)
 subprocess.run(['javac',str(d/'AbortHarness.java')],check=True)
 subprocess.run(['java','-Xcheck:jni','-Djava.library.path='+str(d),'-cp',str(d),'AbortHarness'],check=True)
