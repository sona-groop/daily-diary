#!/usr/bin/env bash
# Window test on a hidden screen, with its own folders, D-Bus, sound and speech.
# Usage: tests/window_check.sh PATH_TO_daily-diary [FOLDER_FOR_PICTURES] [PART]
# The parts (diary, records, library, shared, passwords, clipboard, backup, reminder) run at the same time, each in its own session.
# Needs faketime, Xvfb, xdotool, import (ImageMagick), dbus-run-session and python3 with Atspi.
set -u
APP=$1; HERE=$(cd "$(dirname "$0")" && pwd)
if [ -z "${3:-}" ]; then
  O=$(mktemp -d /tmp/ddo.XXXX); r=0; pids=()
  for p in diary records library shared passwords clipboard backup reminder; do "$0" "$1" "${2:-$O/pics}" $p > "$O/$p" 2>&1 & pids+=($!); done
  for i in "${pids[@]}"; do wait $i || r=1; done
  for p in diary records library shared passwords clipboard backup reminder; do echo "=== $p"; cat "$O/$p"; done
  rm -rf "$O"; [ $r = 0 ] && echo "ALL WINDOW TESTS PASSED" || echo "WINDOW TESTS FAILED"; exit $r
fi
PART=$3
T=$(mktemp -d /tmp/dd.XXXX); PICS=${2:-$T/pics}
mkdir -p "$T/run" "$T/home" "$PICS"; chmod 700 "$T/run"
export XDG_RUNTIME_DIR=$T/run
export HOME=$T/home
export XDG_CONFIG_HOME=$HOME/.config
export XDG_DATA_HOME=$HOME/.local/share
touch "$T/log"
export DAILY_DIARY_COPIED_SECONDS=30     # two minutes in real use
export PART DD_LOG=$T/log HERE T PICS APP
export PATH="$HERE/stubs:$PATH"
unset WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS DISPLAY XAUTHORITY AT_SPI_BUS_ADDRESS NO_AT_BRIDGE
case "$XDG_RUNTIME_DIR$HOME$XDG_DATA_HOME$XDG_CONFIG_HOME" in */home/carol*) echo "not private"; exit 1;; esac
for s in paplay spd-say systemctl; do [ "$(command -v $s)" = "$HERE/stubs/$s" ] || { echo "stand-in $s not first"; exit 1; }; done
TC=$XDG_DATA_HOME/SonaGroop/TalkingCalendar; mkdir -p "$TC"
printf '# p\nCarol\t\n' > "$TC/players.txt"; printf Carol > "$TC/last-player.txt"
export TC
Xvfb -displayfd 5 -screen 0 1280x800x24 -nolisten tcp 5>"$T/display" >/dev/null 2>&1 & X=$!
for i in $(seq 50); do [ -s "$T/display" ] && break; sleep 0.1; done
[ -s "$T/display" ] || { echo "no hidden screen"; kill $X; exit 1; }
export DISPLAY=:$(cat "$T/display")
[ "$DISPLAY" != ":0" ] || { echo "that is the real screen"; exit 1; }
dbus-run-session -- bash "$HERE/steps.sh"; r=$?
kill $X; wait $X 2>/dev/null
echo "--- log"; cat "$T/log"
rm -rf "$T"; exit $r
