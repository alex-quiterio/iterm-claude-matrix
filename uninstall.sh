#!/usr/bin/env bash
# Removes Claude Matrix. Leaves the font and iTerm's Python API setting alone.
set -euo pipefail

LABEL="com.claude-matrix.agent"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
rm -f "$HOME/Library/Application Support/iTerm2/DynamicProfiles/claude-matrix.json"
rm -rf "$HOME/Library/Application Support/claude-matrix"
rm -f "$HOME/.warp/themes/claude-matrix.yaml" "$HOME/.warp/themes/claude-matrix-background.png"

echo "Removed. If Claude Matrix was your default iTerm profile, pick another in Settings → Profiles."
