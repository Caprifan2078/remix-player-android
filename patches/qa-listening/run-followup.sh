#!/usr/bin/env bash
set -euo pipefail
root="$1"
base=$(cd "$(dirname "$0")" && pwd)
python3 "$base/test-fragment-actions.py" "$root"
bash "$base/test-live-overlap.sh" "$root"
src="$root/app/src/main/java/app/remix/player"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
kotlinc "$src/AudioCore.kt" "$src/WordLyrics.kt" "$src/SubtitleExport.kt" "$root/tests/OriginalSubtitleExport.kt" "$base/SubtitleIndependentTest.kt" "$base/SubtitleStressTest.kt" -include-runtime -d "$tmp/srt.jar"
java -cp "$tmp/srt.jar" app.remix.player.SubtitleIndependentTestKt
java -Xmx256m -cp "$tmp/srt.jar" app.remix.player.SubtitleStressTestKt "$tmp/sample.srt"
