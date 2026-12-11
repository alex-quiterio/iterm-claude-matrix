#!/usr/bin/env bash
# Installs Claude Matrix: the iTerm profile, its fractal backgrounds and the Operator Live panel.
# Safe to run again: it updates the profile in place and restarts the agent.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
DATA="$HOME/Library/Application Support/claude-matrix"
PROFILES="$HOME/Library/Application Support/iTerm2/DynamicProfiles"
PROFILE_FILE="$PROFILES/claude-matrix.json"
LABEL="com.claude-matrix.agent"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
UV="$(command -v uv || true)"

say() { printf '\033[32m▸\033[0m %s\n' "$*"; }

[[ "$(uname)" == "Darwin" ]] || { echo "macOS only"; exit 1; }
[[ -d /Applications/iTerm.app ]] || { echo "iTerm2 is not installed"; exit 1; }
[[ -n "$UV" ]] || { echo "uv is required: brew install uv"; exit 1; }

if ! ls "$HOME/Library/Fonts" /Library/Fonts 2>/dev/null | grep -q JetBrainsMonoNerdFontMono; then
  if command -v brew >/dev/null; then
    say "Installing JetBrains Mono Nerd Font"
    brew install --cask font-jetbrains-mono-nerd-font
  else
    say "Install JetBrains Mono Nerd Font yourself, or the profile falls back to the system font"
  fi
fi

mkdir -p "$DATA/tabs" "$PROFILES" "$HOME/Library/LaunchAgents"

if [[ ! -f "$DATA/background.png" ]]; then
  say "Drawing the profile background (a few seconds)"
  (cd "$REPO" && "$UV" run --quiet --with numpy --with pillow python -c \
    "from claude_matrix.fractals import render_background; render_background('$DATA/background.png')")
fi

say "Writing the iTerm profile"
python3 - "$REPO/profile/profile.json" "$PROFILE_FILE" "$DATA/background.png" <<'EOF'
import json, os, plistlib, sys

template, target, background = sys.argv[1:]
profile = json.load(open(template))
guid = profile["Guid"]

# Keep a name the user gave the profile, and the profile it inherits from
name, parent = os.environ.get("CLAUDE_MATRIX_NAME", "Claude Matrix"), None
if os.path.exists(target):
    old = json.load(open(target))["Profiles"][0]
    name = old.get("Name", name)
    parent = old.get("Dynamic Profile Parent Name")
if parent is None:
    prefs = os.path.expanduser("~/Library/Preferences/com.googlecode.iterm2.plist")
    if os.path.exists(prefs):
        p = plistlib.load(open(prefs, "rb"))
        default = p.get("Default Bookmark Guid")
        parent = next((b["Name"] for b in p.get("New Bookmarks", [])
                       if b.get("Guid") == default and b.get("Guid") != guid), None)

profile.update({"Name": name, "Background Image Location": background})
if parent:
    profile["Dynamic Profile Parent Name"] = parent
json.dump({"Profiles": [profile]}, open(target, "w"), indent=2)
print(f"  profile '{name}'" + (f", inherits from '{parent}'" if parent else ""))
EOF

if [[ -d /Applications/Warp.app || -d "$HOME/.warp" ]]; then
  say "Adding the Warp theme"
  mkdir -p "$HOME/.warp/themes"
  cp "$REPO/warp/claude-matrix.yaml" "$HOME/.warp/themes/claude-matrix.yaml"
  cp "$DATA/background.png" "$HOME/.warp/themes/claude-matrix-background.png"
fi

say "Turning on iTerm's Python API"
defaults write com.googlecode.iterm2 EnableAPIServer -bool true

say "Installing the login agent"
sed -e "s#__UV__#$UV#" -e "s#__REPO__#$REPO#g" -e "s#__HOME__#$HOME#g" \
  "$REPO/launchd/agent.plist" > "$PLIST"
plutil -lint "$PLIST" >/dev/null
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"

cat <<EOF

Done. Three steps in iTerm:
  1. Settings → Profiles → $(python3 -c "import json;print(json.load(open('$PROFILE_FILE'))['Profiles'][0]['Name'])") → Other Actions → Set as Default
  2. If iTerm asks whether to allow the Claude Matrix script, choose Always Allow
  3. View → Toolbelt → Show Toolbelt, then tick Claude in the Toolbelt menu

In Claude Code, run /config and set Notifications to iTerm2.
Logs: ~/Library/Logs/claude-matrix.log
EOF
