package app.remix.player.research

import java.util.Locale

/** Map decoded ID3 TXXX / Vorbis-comment pairs. No file parsing or audio mutation. */
object ReplayGainMetadata {
    private val keys=setOf("REPLAYGAIN_TRACK_GAIN","REPLAYGAIN_TRACK_PEAK","REPLAYGAIN_ALBUM_GAIN","REPLAYGAIN_ALBUM_PEAK")
    fun parse(entries:Iterable<Pair<String,String>>):ReplayGainProbe.Tags {
        val values=mutableMapOf<String,Double?>()
        for((rawKey,rawValue) in entries){
            if(rawKey.length>64)continue
            val key=rawKey.uppercase(Locale.ROOT)
            if(key !in keys)continue
            val value=if(key.endsWith("_GAIN"))ReplayGainProbe.gain(rawValue) else ReplayGainProbe.peak(rawValue)
            // Identical duplicates are harmless; malformed or conflicting duplicates poison this field.
            if(key !in values)values[key]=value
            else if(values[key]!=value)values[key]=null
        }
        return ReplayGainProbe.Tags(values["REPLAYGAIN_TRACK_GAIN"],values["REPLAYGAIN_TRACK_PEAK"],values["REPLAYGAIN_ALBUM_GAIN"],values["REPLAYGAIN_ALBUM_PEAK"])
    }
}

object ReplayGainFileProbe {
    @JvmStatic fun main(args:Array<String>){
        if(args.contentEquals(arrayOf("--selftest"))){
            val p=ReplayGainMetadata
            val key="REPLAYGAIN_TRACK_GAIN"
            check(p.parse(listOf(key to "-5 dB",key.lowercase() to "-5.0")).trackGain==-5.0)
            check(p.parse(listOf(key to "-5",key to "-4",key to "-5")).trackGain==null)
            check(p.parse(listOf(key to "broken",key to "-5")).trackGain==null)
            check(p.parse(listOf(key to "-5",key to "broken")).trackGain==null)
            check(p.parse(listOf("REPLAYGAIN_TRACK_PEAK" to "0.8","replaygain_album_peak" to "1.1")).albumPeak==1.1)
            check(p.parse(listOf("R128_TRACK_GAIN" to "256","REPLAYGAIN_TRACK_GAIN_EXTRA" to "5")).trackGain==null)
            println("PASS: six decoded-metadata cases (duplicates, invalid, case and unrelated tags)");return
        }
        require(args.size==1)
        val entries=generateSequence(::readLine).mapNotNull{line->
            val i=line.indexOf('\t');if(i<=0)null else line.substring(0,i) to line.substring(i+1)
        }.asIterable()
        val r=ReplayGainProbe.calculate(ReplayGainMetadata.parse(entries),ReplayGainProbe.Mode.valueOf(args[0]))
        println("${r.multiplier}\t${r.limited}\t${r.source}")
    }
}
