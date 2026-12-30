#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
# Starts Keeper Keyring from this folder (the Linux download from GitHub). The first time, it installs
# Keeper Keyring for you with scripts/linux-installer.sh (with a menu entry), then starts it.
HERE=$(cd "$(dirname "$0")" && pwd)
for c in "$HOME/.local/bin/daily-diary" "$HOME/.nix-profile/bin/daily-diary"; do
  [ -x "$c" ] && [ -z "${STARTER_RAN:-}" ] && exec "$c" "$@"
done
if [ -z "${STARTER_RAN:-}" ]; then
  STARTER_RAN=1; export STARTER_RAN
  echo "Keeper Keyring is not installed yet. Installing it now."
  APP_SOURCE="$HERE" bash "$HERE/scripts/linux-installer.sh" || exit 1
  for c in "$HOME/.local/bin/daily-diary" "$HOME/.nix-profile/bin/daily-diary"; do [ -x "$c" ] && exec "$c" "$@"; done
fi
echo "Keeper Keyring could not start. Run: bash \"$HERE/scripts/linux-installer.sh\"" >&2
exit 1
