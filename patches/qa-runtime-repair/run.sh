#!/usr/bin/env bash
set -euo pipefail
root="$1"; here=$(cd "$(dirname "$0")" && pwd); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
src="$root/app/src/main/java/app/remix/player"
{ printf 'package app.remix.player\n'; sed -n '/^internal object ContextualLyricLines/,$p' "$src/LyricTranslation.kt"; } > "$tmp/ContextualLyricLines.kt"
kotlinc "$here/RepairTest.kt" "$tmp/ContextualLyricLines.kt" "$src"/{WhisperModelSpec,TranscriptReuse,LyricsMatch,WhisperDownload,ModelTransferRetry,VerifiedDownload,WorkProgress}.kt -include-runtime -d "$tmp/test.jar"
java -jar "$tmp/test.jar"
bash "$here/wave-test.sh" "$root"
