package app.remix.player

/** In-memory review of the canonical, one-phrase-per-line LRC produced by Whisper. */
class SubtitleDraft(raw: String) {
    private val source = raw.split('\n')
    private val lines = source.map { Lrc.parseLine(it, 0).single() }
    private val original = lines.map { WordLyrics.parse(it).text }
    private val token = Regex("\\S+")
    private val corrections = mutableMapOf<Int, String>()
    val size get() = lines.size

    fun start(index: Int) = lines[index].ms
    fun text(index: Int) = corrections[index] ?: original[index]

    fun update(index: Int, input: String) {
        val value = input.trim()
        if (value == original[index].trim()) {
            corrections.remove(index)
            return
        }
        require(value.isNotEmpty() && value.length <= 1000 &&
            value.none { it in "[]<>" || it.isISOControl() || it == '\u2028' || it == '\u2029' }) {
            "Введите одну строку до 1000 символов без меток времени"
        }
        corrections[index] = value
    }

    private fun correctedRow(index: Int, row: String, value: String): String {
        // Whisper emits a marker per token when a segment has measured word starts.
        // Keep the entire marked row for a single substitution with unchanged spacing.
        if ('<' in row) {
            val oldWords = token.findAll(original[index]).toList()
            val newWords = token.findAll(value).toList()
            if (oldWords.size == newWords.size) {
                val changed = oldWords.indices.singleOrNull { oldWords[it].value != newWords[it].value }
                if (changed != null && original[index].replaceRange(oldWords[changed].range, newWords[changed].value) == value) {
                    val edit = runCatching { TimedLineEdit.open(row, lines[index]) }.getOrNull()
                    if (edit != null && edit.fragments.map { it.text } == oldWords.map { it.value }) {
                        runCatching { edit.replace(newWords.map { it.value }) }.getOrNull()?.let { return it }
                    }
                }
            }
        }
        return row.substringBefore(']') + "]" + value
    }

    fun lrc(): String = source.mapIndexed { index, row ->
        corrections[index]?.let { correctedRow(index, row, it) } ?: row
    }.joinToString("\n")
}
