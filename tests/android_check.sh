#!/usr/bin/env bash
# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3). AGPL-3.0-or-later.
# Runs android_check.py on two pretend phones at the same time, without a window or sound and with private folders.
# Usage: SDK=path/to/android-sdk PYTHON3=python3 tests/android_check.sh [FOLDER_FOR_PICTURES]
set -u
cd "$(dirname "$0")/.."
W=$(mktemp -d /tmp/kka.XXXX); PICS=${1:-$W/pics}; mkdir -p "$PICS"
APK=mobile/android/build/KeeperKeyring.apk
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS AT_SPI_BUS_ADDRESS
phone() {       # PART PORT ADB_PORT
  local w=$W/$1 image=system-images/android-35/google_apis/x86_64 emu r=1
  mkdir -m700 "$w" "$w/home" "$w/run" "$w/avd" "$w/avd/kk.avd"
  export HOME=$w/home XDG_RUNTIME_DIR=$w/run ANDROID_USER_HOME=$w/home/.android ANDROID_AVD_HOME=$w/avd
  export ANDROID_HOME=$SDK ANDROID_SDK_ROOT=$SDK ANDROID_ADB_SERVER_PORT=$3 PULSE_SERVER=unix:/nonexistent ADB=$SDK/platform-tools/adb
  printf 'avd.ini.encoding=UTF-8\npath=%s\ntarget=android-35\n' "$w/avd/kk.avd" > "$w/avd/kk.ini"
  printf '%s\n' AvdId=kk abi.type=x86_64 hw.cpu.arch=x86_64 hw.cpu.ncore=3 hw.ramSize=2560 hw.lcd.density=440 hw.lcd.width=1080 hw.lcd.height=2340 \
    hw.keyboard=yes hw.audioInput=no hw.audioOutput=no disk.dataPartition.size=4G image.sysdir.1=$image/ tag.id=google_apis > "$w/avd/kk.avd/config.ini"
  # Low priority, so a screen reader on the same computer stays quick.
  nice -n 15 "$SDK/emulator/emulator" -avd kk -no-window -no-audio -no-boot-anim -no-snapshot -no-metrics -gpu swiftshader_indirect -port $2 > "$w/log" 2>&1 & emu=$!
  for _ in $(seq 120); do
    [ "$("$ADB" -s emulator-$2 shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] && break
    kill -0 $emu 2>/dev/null || { tail -5 "$w/log"; return 1; }
    sleep 1
  done
  sleep 20      # a new phone is busy for a while after it starts
  PART=$1 timeout 420 "${PYTHON3:-python3}" tests/android_check.py emulator-$2 "$APK" "$PICS" && r=0
  # The phone must be gone before its adb helper, or it starts a new one.
  "$ADB" -s emulator-$2 emu kill >/dev/null 2>&1
  for _ in $(seq 20); do kill -0 $emu 2>/dev/null || break; sleep 1; done
  kill $emu 2>/dev/null; wait $emu 2>/dev/null
  "$ADB" kill-server 2>/dev/null
  return $r
}
( phone diary 5580 5137 ) > "$W/a" 2>&1 & A=$!
( phone passwords 5584 5138 ) > "$W/b" 2>&1 & B=$!
bad=0; wait $A || bad=1; wait $B || bad=1
cat "$W/a" "$W/b"; rm -rf "$W"
[ $bad = 0 ] && echo "ALL ANDROID TESTS PASSED" || echo "ANDROID TESTS FAILED"; exit $bad
