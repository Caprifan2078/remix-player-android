package app.remix.player

fun main() {
    val tracks = listOf("content://music/1", "content://music/2", "content://music/3")
    check(ExportTargetGuard.isLibraryTrack("content://music/1", tracks))
    check(ExportTargetGuard.isLibraryTrack("content://music/3", tracks))
    check(!ExportTargetGuard.isLibraryTrack("content://music/4", tracks))
    check(!ExportTargetGuard.isLibraryTrack("content://music/1", emptyList()))
    check(!ExportTargetGuard.isLibraryTrack("content://music/10", tracks))
    val large = (0 until 10000).map { "content://media/$it" }
    check(ExportTargetGuard.isLibraryTrack("content://media/9999", large))
    check(!ExportTargetGuard.isLibraryTrack("content://media/10000", large))
    println("PASS: exact source URI protection and 10,000-track library")
}
