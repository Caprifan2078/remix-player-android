#!/usr/bin/env bash
# Keep the acceptance gate strict. A restarted Android system is not a passing run.
system_server_pid() {
    local pid
    pid=$(timeout 10s adb shell pidof system_server 2>/dev/null) || return 1
    pid=${pid//$'\r'/}
    [[ $pid =~ ^[1-9][0-9]*$ ]] || return 1
    printf '%s\n' "$pid"
}
emulator_snapshot() {
    local stage=$1
    {
        echo "stage=$stage"
        printf 'system_server_pid='; system_server_pid || echo unavailable
        timeout 15s adb shell 'for key in ro.build.version.sdk ro.config.low_ram dalvik.vm.heapgrowthlimit dalvik.vm.heapsize dalvik.vm.heapstartsize; do printf "%s=" "$key"; getprop "$key"; done; cat /proc/meminfo; dumpsys meminfo system_server' || true
    } > "smoke-output/emulator-health-$stage.txt" 2>&1
}
require_same_system_server() {
    local expected=$1 stage=$2 actual
    emulator_snapshot "$stage"
    actual=$(system_server_pid) || actual=unavailable
    if [[ $actual != "$expected" ]]; then
        printf 'FAIL: Android system_server changed or unavailable at %s (initial=%s current=%s)\n' "$stage" "$expected" "$actual" >&2
        timeout 15s adb logcat -d -b crash > "smoke-output/system-crash-$stage.txt" 2>&1 || true
        return 1
    fi
}
