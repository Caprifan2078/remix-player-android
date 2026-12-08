#!/usr/bin/env bash
set -euo pipefail
src="$1/app/src/main/java/app/remix/player"
base=$(cd "$(dirname "$0")" && pwd)
jar=$(mktemp --suffix=.jar)
trap 'rm -f "$jar"' EXIT
kotlinc "$src"/{LiveOverlap,HandoffGuard,OverlapCore,OverlapStall,SmartCrossfade}.kt "$base"/overlap-test/*.kt -nowarn -include-runtime -d "$jar"
java -Dfile.encoding=UTF-8 -jar "$jar"
