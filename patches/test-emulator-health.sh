#!/usr/bin/env bash
set -euo pipefail
source_dir=$(cd "$(dirname "$0")" && pwd)
# The production helper runs real ADB in CI. Here mock only its external boundary.
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin" "$tmp/smoke-output"
export PATH="$tmp/bin:$PATH"
cat > "$tmp/bin/adb" <<'MOCK'
#!/usr/bin/env bash
case "$*" in
 'shell pidof system_server')
   case "$MOCK_PID" in unavailable) exit 20;; *) printf '%s\r\n' "$MOCK_PID";; esac;;
 'shell for key '*) printf 'dalvik.vm.heapgrowthlimit=16m\nMemTotal: 2048000 kB\n';;
 'logcat -d -b crash') echo 'mock crash log';;
 *) exit 99;;
esac
MOCK
chmod +x "$tmp/bin/adb"
cd "$tmp"
source "$source_dir/emulator-health.sh"
export MOCK_PID=1882
[[ $(system_server_pid) == 1882 ]]
require_same_system_server 1882 normal
[[ -s smoke-output/emulator-health-normal.txt && ! -e smoke-output/system-crash-normal.txt ]]
grep -q 'dalvik.vm.heapgrowthlimit=16m' smoke-output/emulator-health-normal.txt
for pid in 9999 unavailable '' '0' '1 2' 'error: device offline'; do
 export MOCK_PID="$pid"
 if require_same_system_server 1882 broken 2>/dev/null; then echo "unexpected success: $pid"; exit 1; fi
 grep -q 'mock crash log' smoke-output/system-crash-broken.txt
 [[ -s smoke-output/emulator-health-broken.txt ]]
done
export MOCK_PID=1882
require_same_system_server 1882 retry
printf 'PASS: healthy, changed PID, unavailable, empty, zero, multiple PIDs, malformed output, recovery; diagnostic files retained\n'
