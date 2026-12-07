package app.remix.player

import java.nio.ByteBuffer
import kotlin.math.roundToInt

/** Bounded mono payload for the selected excerpt. The caller owns the WAV header. */
internal class ClipPcm(val rate: Int, val channels: Int, seconds: Int) {
    private val limit = rate * seconds
    val wav = ByteArray(44 + limit * 2)
    var frames = 0
        private set
    val full get() = frames == limit
    private var bytes = 0
    private fun emit(sample: Int) {
        wav[44 + bytes++] = sample.toByte()
        wav[44 + bytes++] = (sample shr 8).toByte()
    }
    private val stereo = if (channels == 2) AnalysisMono {
        emit((it * 32768).roundToInt().coerceIn(-32768,32767))
    } else null

    fun append(input: ByteBuffer, available: Int) {
        repeat(minOf(available, limit - frames)) { i ->
            if (i % 4096 == 0 && Thread.currentThread().isInterrupted) throw InterruptedException()
            if (stereo != null) {
                stereo.frame(input.short / 32768.0, input.short / 32768.0)
            } else {
                var sum = 0
                repeat(channels) { sum += input.short }
                emit(sum / channels)
            }
            frames++
        }
    }

    fun finish(): Int {
        stereo?.finish()
        check(bytes == frames * 2)
        return bytes
    }
}
