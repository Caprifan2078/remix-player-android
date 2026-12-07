#!/usr/bin/env bash
set -uo pipefail
status=0
mkdir -p smoke-output
source patches/emulator-health.sh
initial_system_server=$(system_server_pid) || { emulator_snapshot before; echo 'FAIL: system_server unavailable before smoke tests' >&2; exit 1; }
emulator_snapshot before
# Startup already captures a fresh library hierarchy after Home -> relaunch.
# Audit that foreground snapshot; a third launch can race the emulator launcher.
if bash patches/startup-smoke.sh "$2" && [ -s smoke-output/relaunch.xml ]; then
    python3 patches/check-transport-ui.py smoke-output/relaunch.xml | tee smoke-output/accessibility.log || status=1
else
    echo 'FAIL: startup did not produce an accepted relaunch hierarchy; accessibility audit not run' >&2
    status=1
fi
require_same_system_server "$initial_system_server" after-startup || exit 1
bash "$1/tests/android-playback.sh" "$3" || status=1
require_same_system_server "$initial_system_server" after-instrumentation || exit 1
# Direct instrumentation now verifies real mixer buttons, service, position, pause and lyrics spans.
# uiautomator dump waits for idle, and cannot capture a continuously updating playback screen.
for name in mixer-resumed mixer-paused karaoke-word karaoke-seek compact-library expanded-player effects-catalog lyrics-clean lyrics-empty-simplified fragment-search transitions live-transitions settings-grouped settings-models drawer-appearance-icons lyrics-plain-translation lyrics-search-second-page widget-compact widget-adaptive widget-cover widget-battery widget-effects widget-studio wave-palettes; do
    adb exec-out run-as app.remix.player cat "files/qa-$name.png" > "smoke-output/$name.png" || status=1
    python3 -c 'import sys; assert open(sys.argv[1],"rb").read(8)==b"\x89PNG\r\n\x1a\n"' "smoke-output/$name.png" || status=1
done
adb shell am force-stop app.remix.player || status=1
python3 patches/ui-navigation-smoke.py | tee smoke-output/navigation.log || status=1
python3 patches/check-test-identities.py smoke-output/instrumentation.txt "$1/app/src/androidTest" | tee smoke-output/test-identities.log || status=1
require_same_system_server "$initial_system_server" after-navigation || status=1
exit "$status"
