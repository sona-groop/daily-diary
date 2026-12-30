#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
# Installs dist/KeeperKeyring-Linux.tar.gz in a private container, as a normal user, and opens the window there.
#   nix-shell -p podman --run 'bash tests/distro_check.sh debian:stable'     (or ubuntu:latest, fedora:latest, archlinux:latest)
set -euo pipefail
cd "$(dirname "$0")/.."
IMG=$1
case $IMG in
  debian*|ubuntu*) PREP="export DEBIAN_FRONTEND=noninteractive; apt-get update -qq && apt-get install -y -qq sudo curl ca-certificates xvfb dbus xdotool >/dev/null 2>&1" ;;
  fedora*) PREP="dnf install -y -q sudo curl xorg-x11-server-Xvfb dbus-daemon xdotool findutils >/dev/null 2>&1" ;;
  archlinux*) PREP="pacman -Syu --noconfirm --needed sudo curl xorg-server-xvfb dbus xdotool >/dev/null 2>&1" ;;
  *) echo "unknown image"; exit 1 ;;
esac
podman run --rm --memory 2g -v "$PWD/dist:/dist:ro" "docker.io/library/$IMG" bash -c "
$PREP
useradd -m t; echo 't ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/t
su - t -c '
  mkdir /tmp/x && cd /tmp/x && tar xzf /dist/KeeperKeyring-Linux.tar.gz && bash KeeperKeyring/scripts/build-linux.sh 2>&1 | grep -E \"needs|Installed|rror\"
  ls ~/.local/share/applications
  ~/.local/bin/daily-diary --version
  cd ~/.local/share/daily-diary-program && python3 tests/test_core.py 2>&1 | tail -1
  Xvfb :5 -screen 0 1024x768x24 -nolisten tcp >/dev/null 2>&1 & sleep 2
  export DISPLAY=:5
  dbus-run-session -- ~/.local/bin/daily-diary >/tmp/out 2>&1 & 
  for i in 1 2 3 4 5 6 7 8 9 10; do sleep 1; xdotool search --name \"^Keeper Keyring\$\" >/dev/null 2>&1 && { echo \"DISTRO TEST PASSED\"; exit 0; }; done
  cat /tmp/out; echo \"DISTRO TEST FAILED\"
'"
