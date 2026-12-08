internal object ContextualLyricLines {
    private const val MAX_LINES = 6
    private const val MAX_CHARS = 600
    private fun cancelled() { if (Thread.currentThread().isInterrupted) throw InterruptedException() }
    /** Oversized individual rows otherwise bypass the contextual block limit.
     * Split at a whitespace boundary where possible; never split a surrogate pair. */
    private fun translateLong(line: String, request: (String) -> String): String {
        val text=line.trim()
        val out=StringBuilder();var start=0;var join=""
        while(start<text.length){
            cancelled()
            var end=minOf(start+MAX_CHARS,text.length)
            if(end<text.length&&text[end-1].isHighSurrogate()&&text[end].isLowSurrogate())end--
            if(end<text.length&&!text[end].isWhitespace()){
                var boundary=end-1
                while(boundary>start&&!text[boundary].isWhitespace())boundary--
                if(boundary>start)end=boundary
            }
            val piece=text.substring(start,end).trim()
            require(piece.isNotBlank()){"Пустой фрагмент текста"}
            val translated=request(piece).trim().replace(Regex("\\s+")," ")
            cancelled();require(translated.isNotBlank()){"Пустая строка перевода"}
            out.append(join).append(translated)
            start=end;join=""
            while(start<text.length&&text[start].isWhitespace()){start++;join=" "}
        }
        return out.toString()
    }
    fun translate(lines: List<String>, request: (String) -> String, progress: (Int) -> Unit = {}): List<String> {
        require(lines.size in 1..2000)
        val out = ArrayList<String>(lines.size)
        var i = 0
        while (i < lines.size) {
            cancelled()
            if (lines[i].isBlank()) { out.add(""); i++; progress(i); cancelled(); continue }
            if(lines[i].length>MAX_CHARS){
                out.add(translateLong(lines[i],request));i++;progress(i);cancelled();continue
            }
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
