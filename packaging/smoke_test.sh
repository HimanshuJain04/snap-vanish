#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
app="$root/dist/snap-vanish.app/Contents/MacOS/snap-vanish"
run_seconds=20
pid=""
home="$(mktemp -d)"
trap 'if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi; rm -rf "$home"' EXIT

mkdir -p "$home/Library/Application Support/snap-vanish"
printf 'send_on_launch = false\n' > "$home/Library/Application Support/snap-vanish/config.toml"

HOME="$home" QT_QPA_PLATFORM=offscreen "$app" --fake-camera "$root/src/snap_vanish/assets/clouds.png" > "$home/run.log" 2>&1 &
pid=$!
sleep "$run_seconds"

if ! kill -0 "$pid" 2>/dev/null; then
    cat "$home/run.log"
    echo "snap-vanish quit during the smoke test"
    exit 1
fi
log="$home/Library/Logs/snap-vanish/snap-vanish.log"
if [ -f "$log" ] && grep -qE "ERROR|CRITICAL" "$log"; then
    cat "$log"
    echo "snap-vanish logged an error during the smoke test"
    exit 1
fi
echo "snap-vanish ran for $run_seconds s without errors"
