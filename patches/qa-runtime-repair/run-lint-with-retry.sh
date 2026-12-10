#!/usr/bin/env bash
set -uo pipefail
log=$(mktemp)
trap 'rm -f "$log"' EXIT
delay=${REMIX_LINT_RETRY_DELAY:-5}
[[ "$delay" =~ ^[0-9]+$ ]] && (( delay <= 60 )) || { echo 'Invalid lint retry delay' >&2; exit 2; }
for attempt in 1 2 3; do
    gradle --no-daemon :app:lintDebug --stacktrace 2>&1 | tee "$log"
    result=${PIPESTATUS[0]}
    if (( result == 0 )); then exit 0; fi
    if (( attempt == 3 )) || ! grep -Fq 'Received status code 429' "$log"; then exit "$result"; fi
    echo "Maven returned HTTP 429; retrying lint ($attempt/3)."
    sleep "$delay"
done
