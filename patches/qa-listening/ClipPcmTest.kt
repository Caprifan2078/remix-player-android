package app.remix.player

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.*

fun main() {
    val rate = 16000
    val samples = ShortArray(rate) { (12000 * sin(2 * PI * 440 * it / rate)).roundToInt().toShort() }
    fun render(channels: Int, right: (Int) -> Int): List<Short> {
        val clip = ClipPcm(rate, channels, 1)
        for (start in samples.indices step 317) {
            val end = min(start + 317, samples.size)
            val b = ByteBuffer.allocate((end-start)*channels*2).order(ByteOrder.LITTLE_ENDIAN)
            for (i in start until end) {
                b.putShort(samples[i])
                repeat(channels-1) { b.putShort(right(samples[i].toInt()).toShort()) }
            }
            b.flip()
            clip.append(b,end-start)
        }
        check(clip.full)
        clip.append(ByteBuffer.allocate(0),100)
        check(clip.finish()==2*rate)
        return ByteBuffer.wrap(clip.wav,44,2*rate).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer().let { b -> List(rate){b.get()} }
    }
    for (out in listOf(render(1){it},render(2){it},render(2){-it},render(2){0},render(6){it})) {
        check(out==samples.toList())
    }
    val short = ClipPcm(rate,2,10)
    short.append(ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).apply { putShort(100);putShort(-100);flip() },1)
    check(!short.full && short.finish()==2 && short.wav[44]==100.toByte())
    val rms = sqrt(samples.sumOf { it.toDouble()*it } / rate)
    println("PASS: mono, stereo, opposite polarity, single channel, surround, split buffers, short input, cap. Opposite-polarity RMS: legacy 0, corrected "+rms.roundToInt())
}
