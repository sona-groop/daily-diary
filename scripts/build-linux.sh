#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
# Installs Keeper Keyring for you from this copy of the source, with a menu entry:
#   bash scripts/build-linux.sh
# With Nix on Sona and NixOS; elsewhere with the system's own packages (see linux-installer.sh).
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
FROM_BUILD_LINUX=1 APP_SOURCE=$HERE bash "$HERE/scripts/linux-installer.sh"
