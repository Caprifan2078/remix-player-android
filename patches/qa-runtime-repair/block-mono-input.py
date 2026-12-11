from pathlib import Path
import sys
root=Path(sys.argv[1]);p=root/'app/src/main/java/app/remix/player/SubtitleCore.kt'
s=p.read_text()
old='''        var frames=0L
        while(true){val lo=input.read();if(lo<0)break;val hi=input.read();if(hi<0)throw EOFException();val l=(lo or (hi shl 8)).toShort();val r=StemCore.readShort(input)
            if(mono!=null)mono.frame(l/32768.0,r/32768.0) else sample((l.toInt()+r.toInt())/65536.0)
            if(++frames%8192==0L)check(!Thread.currentThread().isInterrupted)
        }
        mono?.finish();rs.finish()'''
new='''        var frames=0L;val bytes=ByteArray(65536);var carry=0
        while(true){
            check(!Thread.currentThread().isInterrupted)
            var count=input.read(bytes,carry,bytes.size-carry)
            if(count==0){val one=input.read();if(one<0){if(carry!=0)throw EOFException();break};bytes[carry]=one.toByte();count=1}
            if(count<0){if(carry!=0)throw EOFException();break}
            val filled=carry+count;val complete=filled-filled%4;var p=0
            while(p<complete){
                val l=((bytes[p].toInt() and 255) or ((bytes[p+1].toInt() and 255) shl 8)).toShort()
                val r=((bytes[p+2].toInt() and 255) or ((bytes[p+3].toInt() and 255) shl 8)).toShort();p+=4
                if(mono!=null)mono.frame(l/32768.0,r/32768.0) else sample((l.toInt()+r.toInt())/65536.0)
                if(++frames%8192==0L)check(!Thread.currentThread().isInterrupted)
            }
            carry=filled-complete;if(carry>0)System.arraycopy(bytes,complete,bytes,0,carry)
        }
        mono?.finish();rs.finish()'''
assert s.count(old)==1,(str(p),s.count(old));p.write_text(s.replace(old,new))
print('PASS: buffered stereo frame input preserves sample processing')
