#!/usr/bin/env bash
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
kotlinc "$1/app/src/main/java/app/remix/player/VocalConditioning.kt" "$1"/app/src/main/java/app/remix/player/{AnalysisMono,ClipPcm}.kt patches/qa-listening/ClipPcmTest.kt patches/WhisperInputRegression.kt -include-runtime -d "$tmp/test.jar"
java -cp "$tmp/test.jar" app.remix.player.WhisperInputRegressionKt
java -cp "$tmp/test.jar" app.remix.player.ClipPcmTestKt
