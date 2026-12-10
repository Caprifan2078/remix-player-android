package app.remix.player

import java.security.MessageDigest
import java.util.Locale

internal object MediaFeedbackPolicy {
    /** Distributed sample: chorus alone and a long first verse must not monopolize detection. */
    fun languageSample(lines:List<String>):String {
        val clean=lines.asSequence().map{it.trim()}.filter{it.any(Char::isLetter)}.distinct().take(2000).toList()
        if(clean.isEmpty())return ""
        val count=minOf(12,clean.size)
        return (0 until count).map{i->
            val row=clean[if(count==1)0 else i*(clean.size-1)/(count-1)]
            var end=minOf(340,row.length)
            if(end<row.length&&row[end-1].isHighSurrogate()&&row[end].isLowSurrogate())end--
            row.substring(0,end)
        }.joinToString("\n")
    }
    fun languageCode(tag:String):String?=tag.trim().lowercase(Locale.ROOT).substringBefore('-').takeIf{it.matches(Regex("[a-z]{2,3}"))&&it!="und"}
    fun canStage(size:Long,disk:Long):Boolean=size>0&&disk>32L*1024*1024&&size<disk-32L*1024*1024
    fun artworkHash(bytes:ByteArray):String=MessageDigest.getInstance("SHA-256").digest(bytes).joinToString(""){"%02x".format(Locale.ROOT,it.toInt() and 255)}
}
