#!/usr/bin/env bash
# Install the patched Tellie.app from this repo into /Applications.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$HERE/Tellie.app"
DEST="${DEST:-/Applications/Tellie.app}"

if [[ ! -d "$SRC" ]]; then
  echo "error: $SRC not found" >&2
  exit 1
fi

if pgrep -x Tellie >/dev/null 2>&1; then
  echo "Quitting running Tellie..."
  osascript -e 'tell application "Tellie" to quit' >/dev/null 2>&1 || true
  sleep 1
  pkill -x Tellie 2>/dev/null || true
fi

echo "Installing patched Tellie to $DEST..."
rm -rf "$DEST"
ditto "$SRC" "$DEST"

# Ad-hoc signature is not notarized: clear quarantine so Gatekeeper does not block it.
xattr -dr com.apple.quarantine "$DEST" 2>/dev/null || true

codesign --verify --deep --strict "$DEST"
echo "Signature valid."

# Keep Sparkle from replacing the patched build with a stock update.
defaults write io.skytech.Tellie SUAutomaticallyUpdate -bool NO 2>/dev/null || true
defaults write io.skytech.Tellie SUEnableAutomaticChecks -bool NO 2>/dev/null || true

echo
echo "Done. Launch Tellie from /Applications or Launchpad."
echo "All Pro features are unlocked permanently."
echo "Note: the license card in Settings may still show trial wording; it is cosmetic."
