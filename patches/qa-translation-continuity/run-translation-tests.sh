#!/usr/bin/env bash
set -euo pipefail
root="$1"
base=$(cd "$(dirname "$0")" && pwd)
src="$root/app/src/main/java/app/remix/player"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
python3 - "$src" "$tmp" <<'PY'
from pathlib import Path
import sys
s,t=map(Path,sys.argv[1:]);p=(s/'PortableSettings.kt').read_text();p=p[p.index('    fun translationInput('):p.index('    data class PresetsMerge')]
(t/'PortableSettings.kt').write_text('package app.remix.player\nobject PortableSettings {\n'+p+'}\n')
p=(s/'LyricTranslation.kt').read_text();(t/'ContextualLyricLines.kt').write_text('package app.remix.player\n\n'+p[p.index('internal object ContextualLyricLines {'):])
PY
kotlinc "$src"/{AudioCore,WordLyrics,LyricDocument,LyricVersionCache,TimeStretch,StemCore,BackupCore,TranslationContinuity}.kt "$tmp/PortableSettings.kt" "$tmp/ContextualLyricLines.kt" "$base"/{OriginalContextualLyricLines,TranslationContinuityTest,ContextualLongLineTest,ContextualCompatibilityTest,BackupAdversarialTest}.kt "$base/../qa-runtime-repair/TranslationContextMarkerTest.kt" -include-runtime -d "$tmp/tests.jar"
java -Xmx256m -cp "$tmp/tests.jar" app.remix.player.TranslationContinuityTestKt fixed
java -Xmx256m -cp "$tmp/tests.jar" app.remix.player.ContextualLongLineTestKt fixed
java -Xmx256m -cp "$tmp/tests.jar" app.remix.player.ContextualCompatibilityTestKt
java -Xmx128m -cp "$tmp/tests.jar" app.remix.player.BackupAdversarialTestKt
java -Xmx128m -cp "$tmp/tests.jar" app.remix.player.TranslationContextMarkerTestKt
python3 "$base/test-translation-binding.py" "$root"
