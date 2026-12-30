#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
# Makes dist/KeeperKeyring-Linux.tar.gz and dist/KeeperKeyring-Linux-Installer.sh from a commit or tag:
#   bash scripts/make-linux-download.sh [TAG]     (default: the newest commit)
set -euo pipefail
cd "$(dirname "$0")/.."
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
mkdir -p dist
git archive --prefix=KeeperKeyring/ "${1:-HEAD}" -- . ':!mobile' ':!windows' | tar x -C "$W"
# Only the starter is marked as a program: Daily Updater starts the first one it finds.
find "$W/KeeperKeyring" -type f -exec chmod a-x {} +
cp "$W/KeeperKeyring/scripts/linux-starter.sh" "$W/KeeperKeyring/daily-diary"
chmod +x "$W/KeeperKeyring/daily-diary"
tar czf dist/KeeperKeyring-Linux.tar.gz --owner=0 --group=0 --sort=name -C "$W" KeeperKeyring
cp scripts/linux-installer.sh dist/KeeperKeyring-Linux-Installer.sh
