package app.remix.player

import java.io.File
import java.io.InputStream
import java.io.EOFException

/** Direct 16 kHz mono PCM WAV input: no upsample/downsample round trip. */
object WhisperPcmWave {
    private const val MAX_BYTES=900L*16000*2
    private const val MAX_HEADER=1024L*1024
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException("Отменено")}
    private fun readInto(input:InputStream,b:ByteArray,n:Int):Boolean {
        var at=0
        while(at<n){cancelled();val k=input.read(b,at,n-at);cancelled();if(k<0)return false;if(k==0){val x=input.read();cancelled();if(x<0)return false;b[at++]=x.toByte()}else at+=k}
        return true
    }
    private fun read(input:InputStream,n:Int):ByteArray? = ByteArray(n).takeIf{readInto(input,it,n)}
    private fun u16(b:ByteArray,i:Int)=(b[i].toInt() and 255) or ((b[i+1].toInt() and 255) shl 8)
    private fun u32(b:ByteArray,i:Int)=u16(b,i).toLong() or (u16(b,i+2).toLong() shl 16)
    private fun tag(b:ByteArray,i:Int)=String(b,i,4,Charsets.US_ASCII)
    private fun skip(input:InputStream,n:Long):Boolean {
        var left=n
        while(left>0){val k=minOf(left,8192L).toInt();if(read(input,k)==null)return false;left-=k}
        return true
    }
    /** Unsupported formats fall back before writing; a truncated recognized data chunk fails. */
    fun copyMono16k(input:InputStream,dest:File):Boolean {
        val head=read(input,12)?:return false
        if(tag(head,0)!="RIFF"||tag(head,8)!="WAVE")return false
        val end=u32(head,4)+8;var pos=12L;var format=false
        while(pos+8<=end&&pos+8<=MAX_HEADER){
            val h=read(input,8)?:return false;pos+=8
            val size=u32(h,4);val padded=size+(size and 1)
            if(padded>end-pos)return false
            when(tag(h,0)){
                "fmt "->{
                    if(format||size<16||size>MAX_HEADER-pos)return false
                    val f=read(input,16)?:return false
                    if(u16(f,0)!=1||u16(f,2)!=1||u32(f,4)!=16000L||u32(f,8)!=32000L||u16(f,12)!=2||u16(f,14)!=16)return false
                    if(!skip(input,padded-16))return false
                    format=true
                }
                "data"->{
                    if(!format||size !in 2..MAX_BYTES||size%2!=0L)return false
                    dest.outputStream().buffered().use{out->
                        var left=size;val buffer=ByteArray(minOf(left,65536L).toInt())
                        while(left>0){val k=minOf(left,buffer.size.toLong()).toInt();if(!readInto(input,buffer,k))throw EOFException("Неполный WAV");out.write(buffer,0,k);left-=k}
                    }
                    cancelled();return true
                }
                else->{if(padded>MAX_HEADER-pos||!skip(input,padded))return false}
            }
            pos+=padded
        }
        return false
    }
    fun emitMono16k(input:InputStream,bytes:Long,emit:(Short)->Unit){
        require(bytes in 2..MAX_BYTES&&bytes%2==0L)
        var left=bytes
        while(left>0){cancelled();val b=read(input,minOf(left,8192L).toInt())?:throw EOFException("Неполный PCM")
            for(i in b.indices step 2){cancelled();emit(u16(b,i).toShort())};left-=b.size}
        cancelled()
    }
}
