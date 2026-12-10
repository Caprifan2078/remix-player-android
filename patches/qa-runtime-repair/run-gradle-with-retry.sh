#!/usr/bin/env bash
set -uo pipefail
task=${1:-}
case "$task" in :app:lintDebug|:app:assembleDebug) ;; *) echo 'Unsupported Gradle task' >&2; exit 2;; esac
log=$(mktemp)
trap 'rm -f "$log"' EXIT
delay=${REMIX_LINT_RETRY_DELAY:-5}
[[ "$delay" =~ ^[0-9]+$ ]] && (( delay <= 60 )) || { echo 'Invalid retry delay' >&2; exit 2; }
for attempt in 1 2 3; do
    gradle --no-daemon "$task" --stacktrace 2>&1 | tee "$log"
    result=${PIPESTATUS[0]}
    if (( result == 0 )); then exit 0; fi
    if (( attempt == 3 )) || ! grep -Fq 'Received status code 429' "$log"; then exit "$result"; fi
    echo "Maven returned HTTP 429; retrying $task ($attempt/3)."
    sleep "$delay"
done
