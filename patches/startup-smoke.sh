#!/usr/bin/env bash
set -euo pipefail
mkdir -p smoke-output
# Preserve crash evidence even when a foreground/transport assertion fails.
trap 'adb logcat -d -t 2000 > smoke-output/logcat.txt || true; adb exec-out screencap -p > smoke-output/screen.png || true' EXIT
adb install -r "$1"
adb logcat -c
# The bounded fresh-hierarchy gate already retries transient ADB/activity-manager
# disconnects. Do not issue an unprotected launch before it.
python3 patches/startup-ui.py smoke-output/ui.xml | tee smoke-output/launch.txt
grep -q 'Моя музыка' smoke-output/ui.xml
grep -q 'Найти музыку на телефоне' smoke-output/ui.xml
adb shell input keyevent KEYCODE_HOME
sleep 1
# Verify a second, fresh app-owned hierarchy after returning from Home.
python3 patches/startup-ui.py smoke-output/relaunch.xml | tee smoke-output/relaunch.txt
adb shell pidof app.remix.player
adb logcat -d -s AndroidRuntime:E > smoke-output/crashes.txt
if grep -q 'FATAL EXCEPTION' smoke-output/crashes.txt; then exit 1; fi
