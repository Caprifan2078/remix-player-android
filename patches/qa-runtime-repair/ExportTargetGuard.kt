package app.remix.player

/** Exact URI matches only: providers may expose the same document via aliases. */
internal object ExportTargetGuard {
    fun isLibraryTrack(destination: String, tracks: Iterable<String>): Boolean =
        tracks.any { it == destination }
}
