package app.remix.player

import java.io.File
import kotlin.random.Random

fun main(args:Array<String>){
    val r=Random(1732026)
    data class Row(val ms:Long,val original:String,val translation:String,val expected:String)
    val variants=listOf("Один" to "Один", "один\n\nдва" to "один два", "а\r\nб" to "а б", "a\u0000b" to "a b", "a\u0085b" to "a b", "a\u2028b" to "a b", "a\u2029b" to "a b", "中文" to "中文", "🙂" to "🙂", "" to "", " \t " to "")
    fun lrcStamp(ms:Long)="%02d:%02d.%03d".format(java.util.Locale.ROOT,ms/60000,ms/1000%60,ms%1000)
    fun srtStamp(ms:Long)="%02d:%02d:%02d,%03d".format(java.util.Locale.ROOT,ms/3600000,ms/60000%60,ms/1000%60,ms%1000)
    var cuesChecked=0;var rowsChecked=0
    repeat(2500){i->
        val offset=r.nextLong(-999,1000)
        var time=1000L
        val rows=List(r.nextInt(1,30)){j->
            if(j==0||r.nextBoolean())time+=r.nextLong(1,5000)
            val original=listOf("One", "Два", "Один", "中文", "🙂", "Line $j").random(r)
            val (translation,expected)=variants.random(r)
            Row(time,original,translation,expected)
        }
        val raw="[offset: $offset]\n"+rows.joinToString("\n"){"[${lrcStamp(it.ms)}]${it.original}"}
        // Verify legacy output byte-for-byte independently of the bilingual path.
        check(OriginalSubtitleExport.srt(raw)==SubtitleExport.srt(raw)){"monolingual case $i"}
        val output=SubtitleExport.srt(raw,rows.map{it.translation})
        val blocks=output.trimEnd('\n').split("\n\n")
        val groups=rows.groupBy{it.ms+offset}.toList()
        check(blocks.size==groups.size){"block count $i"}
        groups.forEachIndexed{j,(start,group)->
            val lines=blocks[j].split('\n')
            val end=minOf(start+if(j==groups.lastIndex)4000L else 6000L,groups.getOrNull(j+1)?.first?:Long.MAX_VALUE)
            check(lines[0]==(j+1).toString()&&lines[1]=="${srtStamp(start)} --> ${srtStamp(end)}"){"time $i/$j"}
            val expected=group.flatMap{listOf(it.original,it.expected).filter(String::isNotBlank)}
            check(lines.drop(2)==expected){"pair/order $i/$j"}
            cuesChecked++;rowsChecked+=group.size
        }
    }
    println("PASS: 2500 randomized documents, $cuesChecked SRT cues, $rowsChecked original/translation rows; 2500 byte-exact monolingual comparisons")
    val raw="[offset: 500]\n[00:01.000]Hello\n[00:01.000]Hi\n[00:05.000]World"
    val output=SubtitleExport.srt(raw,listOf("Привет","Привет","мир\n\n99\n00:00:06,000 --> 00:00:07,000\nстрока"))
    File(args[0]).writeText(output)
}
