# Claude Matrix

A green phosphor iTerm2 setup for working with Claude Code.

- **A profile tuned for Claude Code.** JetBrains Mono Nerd Font, left Option as Meta (so Option+arrow
  jumps words and Option+Enter adds a new line), iTerm notifications on, and a silent bell that
  badges the tab instead of flashing. Every palette color passes the WCAG 4.5:1 contrast check
  against the background, and blue, magenta and cyan stay distinct from green.
- **A fractal for every tab.** Each new tab gets its own random Julia set, drawn in about a second.
  Until it is ready, the profile's Mandelbrot background shows.
- **Operator Live**, a panel in iTerm's Toolbelt. It shows your open Claude Code sessions (status,
  branch, title, context use, model, last tool), today's tokens, cache hits and output per hour,
  the tools used most, and the latest agents. It reads Claude Code's local files under
  `~/.claude`, and nothing leaves your machine. It opens by itself when Claude Code starts in the
  tab in front of you.

## Requirements

- macOS
- [iTerm2](https://iterm2.com) 3.5 or later
- [uv](https://docs.astral.sh/uv/), which runs the Python parts: `brew install uv`
- [Homebrew](https://brew.sh), optional, used to install the font

## Install

### 1. Run the installer

```bash
git clone git@github.com:alex-quiterio/iterm-claude-matrix.git
cd iterm-claude-matrix
./install.sh
```

Keep the cloned folder where it is: the login item runs the code from there.

The installer:

1. installs JetBrains Mono Nerd Font with Homebrew, if it is missing
2. draws the profile's background into `~/Library/Application Support/claude-matrix/`
3. adds the **Claude Matrix** profile to iTerm as a Dynamic Profile. It inherits everything from
   your current default profile and changes only the font, colors, keys, bell and background
4. turns on iTerm's Python API, which the fractals and the panel use
5. adds a login item, `com.claude-matrix.agent`, and starts it

### 2. Finish in iTerm

1. **Make it the default profile.** Settings → Profiles → select **Claude Matrix** → Other Actions →
   **Set as Default**. New tabs now use it.
2. **Allow the script.** The first time the agent connects, iTerm asks whether to allow it.
   Choose **Always Allow**.
3. **Check the panel.** Start `claude` in a tab: the Toolbelt opens with the Claude panel within
   about 2 seconds. To open it by hand, use View → Toolbelt → **Show Toolbelt**, then tick
   **Claude** in the **Toolbelt** menu.

### 3. Finish in Claude Code

Run `/config` and set **Notifications** to **iTerm2**. Claude Code then sends a macOS banner
when it needs a permission or finishes a turn in a tab you are not looking at.

### Warp, optional

If Warp is installed, the installer also adds a **Claude Matrix** Warp theme with the same palette
and background. Pick it in Warp: Settings → Appearance → Themes → **Claude Matrix**. If you use
"Sync with OS", pick it as the dark theme. Warp has no scripting interface, so it gets the fixed
background only, without the per-tab fractals or the Claude panel.

### Check that it works

- Open a new tab: it turns green on black, and a fractal appears behind the text within a second
  or two.
- The Claude panel in the Toolbelt lists your open Claude Code sessions.
- `launchctl print gui/$(id -u)/com.claude-matrix.agent | grep state` prints `state = running`.

## Customize

| What | How |
| --- | --- |
| Profile name | `CLAUDE_MATRIX_NAME="My name" ./install.sh` on the first install. Renaming it in iTerm later is fine too: the installer keeps your name, and the agent finds the profile by its id |
| Background strength | Settings → Profiles → Window → **Blend**. Right is darker |
| Fractal brightness | `MAX_BRIGHTNESS` in `claude_matrix/fractals.py`, then reinstall |
| Panel port | `CLAUDE_MATRIX_PORT` in the agent's environment. The default is `47821` |
| Panel opening by itself | It opens once per Claude run, so closing it sticks until Claude starts again. Set `CLAUDE_MATRIX_AUTO_PANEL=0` in the agent's environment to turn it off |
| Images kept on disk | `KEEP` in `agent.py`, 30 by default |

After changing a file, run `./install.sh` again. It updates the profile in place and restarts
the agent. To redraw the profile background, delete
`~/Library/Application Support/claude-matrix/background.png` first.

## Update

```bash
git pull
./install.sh
```

## Troubleshooting

**No fractal in new tabs.** Check the agent is running and read its log:

```bash
launchctl print gui/$(id -u)/com.claude-matrix.agent | grep -E 'state|pid'
tail -20 ~/Library/Logs/claude-matrix.log
```

If iTerm never asked to allow the script, check Settings → General → Magic → **Enable Python
API** is on, then restart the agent:

```bash
launchctl kickstart -k gui/$(id -u)/com.claude-matrix.agent
```

**No Claude entry in the Toolbelt menu.** The agent registers the panel when it connects to iTerm.
Restart the agent as above, then look in the Toolbelt menu again.

**The panel says "panel server not answering".** Another program may hold port `47821`. Check with
`lsof -i :47821`, and set `CLAUDE_MATRIX_PORT` to a free port if so.

**Square boxes instead of icons.** The font is missing. Install it with
`brew install --cask font-jetbrains-mono-nerd-font` and restart iTerm.

**Colors look off in Claude Code.** Run `/theme` in Claude Code and pick a dark theme.

## Uninstall

```bash
./uninstall.sh
```

It removes the login item, the profile and the drawn images. It leaves the font and iTerm's
Python API setting as they are. If Claude Matrix was your default profile, pick another one in
Settings → Profiles.

## How it works

One process, `agent.py`, runs from the login item and holds one connection to iTerm's Python API.
It:

- watches for new sessions on the profile, draws a fractal for each in a worker process, and sets
  it as that session's own background
- serves the panel on `127.0.0.1:47821` and registers it as a Toolbelt tool
- checks the tab in front of you every 2 seconds, and opens the panel when Claude Code starts there
- exits when iTerm stops answering, so launchd starts a fresh copy within 30 seconds

| Path | What |
| --- | --- |
| `install.sh`, `uninstall.sh` | set everything up, and remove it |
| `agent.py` | the agent |
| `claude_matrix/fractals.py` | the profile background and the per-tab fractals |
| `claude_matrix/panel.py` | the panel's data, read from `~/.claude` |
| `panel/index.html` | the panel page |
| `profile/profile.json` | the profile template |
| `launchd/agent.plist` | the login item template |
| `warp/claude-matrix.yaml` | the Warp theme, copied to `~/.warp/themes/` |
| `~/Library/Application Support/claude-matrix/` | the drawn images |
| `~/Library/Logs/claude-matrix.log` | the agent's errors |

The panel shows workflow runs through the agents they start, not as separate runs.
