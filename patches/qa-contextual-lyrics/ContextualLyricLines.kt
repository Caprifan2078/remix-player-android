internal object ContextualLyricLines {
    private const val MAX_LINES = 6
    private const val MAX_CHARS = 600
    fun translate(lines: List<String>, request: (String) -> String, progress: (Int) -> Unit = {}): List<String> {
        require(lines.size in 1..2000)
        val out = ArrayList<String>(lines.size)
        var i = 0
        while (i < lines.size) {
            if (Thread.currentThread().isInterrupted) throw InterruptedException()
            if (lines[i].isBlank()) { out.add(""); i++; progress(i); continue }
            var end = i + 1
            var chars = lines[i].length
            while (end < lines.size && end - i < MAX_LINES && lines[end].isNotBlank() && chars + 1L + lines[end].length <= MAX_CHARS) {
                chars += 1 + lines[end].length; end++
            }
            val block = lines.subList(i, end)
            val candidate = request(block.joinToString("\n")).replace("\r\n", "\n").replace('\r', '\n').trim().split('\n').map { it.trim() }
            if (candidate.size == block.size && candidate.all { it.isNotBlank() }) {
                out.addAll(candidate)
            } else {
                for (line in block) {
                    if (Thread.currentThread().isInterrupted) throw InterruptedException()
                    val single = (if (block.size == 1) candidate.joinToString(" ") else request(line)).trim().replace(Regex("\\s+"), " ")
                    require(single.isNotBlank()) { "Пустая строка перевода" }
                    out.add(single)
                }
            }
            i = end; progress(i)
        }
        return out
    }
}
