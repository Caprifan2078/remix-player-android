package app.remix.player

internal object OriginalContextualLyricLines {
    private const val MAX_LINES = 6
    private const val MAX_CHARS = 600
    private fun cancelled() { if (Thread.currentThread().isInterrupted) throw InterruptedException() }
    fun translate(lines: List<String>, request: (String) -> String, progress: (Int) -> Unit = {}): List<String> {
        require(lines.size in 1..2000)
        val out = ArrayList<String>(lines.size)
        var i = 0
        while (i < lines.size) {
            cancelled()
            if (lines[i].isBlank()) { out.add(""); i++; progress(i); cancelled(); continue }
            var end = i + 1
            var chars = lines[i].length
            while (end < lines.size && end - i < MAX_LINES && lines[end].isNotBlank() && chars + 1L + lines[end].length <= MAX_CHARS) {
                chars += 1 + lines[end].length; end++
            }
            val block = lines.subList(i, end)
            val response = request(block.joinToString("\n"))
            cancelled()
            val candidate = response.replace("\r\n", "\n").replace('\r', '\n').trim().split('\n').map { it.trim() }
            if (candidate.size == block.size && candidate.all { it.isNotBlank() }) {
                out.addAll(candidate)
            } else {
                for (line in block) {
                    cancelled()
                    val single = (if (block.size == 1) candidate.joinToString(" ") else request(line)).trim().replace(Regex("\\s+"), " ")
                    cancelled()
                    require(single.isNotBlank()) { "Пустая строка перевода" }
                    out.add(single)
                }
            }
            cancelled()
            i = end; progress(i)
            cancelled()
        }
        cancelled()
        return out
    }
}
