# Claude Matrix

An iTerm2 setup for working with Claude Code, in green phosphor.

- **A profile** tuned for Claude Code: JetBrains Mono Nerd Font, left Option as Meta (word jumps,
  Option+Enter), iTerm notifications on, a silent bell that badges the tab, and a palette where
  every color stays readable and distinct.
- **A fractal for every tab.** Each new tab on the profile gets its own random Julia set, drawn
  in about a second. Until it is ready, the profile's Mandelbrot background shows.
- **Claude Live**, a panel in iTerm's Toolbelt: your open Claude sessions with status, branch and
  context use, today's tokens and cache hits, output per hour, the tools used most, and the
  latest agents. It reads Claude Code's local files under `~/.claude`, nothing leaves the machine.

## Install

Needs macOS, iTerm2 and [uv](https://docs.astral.sh/uv/).

```bash
./install.sh
```

Then, in iTerm:

1. Settings → Profiles → Claude Matrix → Other Actions → **Set as Default**
2. If iTerm asks whether to allow the script, choose **Always Allow**
3. View → Toolbelt → Show Toolbelt, then tick **Claude** in the Toolbelt menu

And in Claude Code, run `/config` and set Notifications to **iTerm2**.

Running `./install.sh` again updates everything and keeps the profile's name if you renamed it.
Set `CLAUDE_MATRIX_NAME` to choose the name on a first install.

## How it works

One process, `agent.py`, runs from a login item (`com.claude-matrix.agent`) and holds one
connection to iTerm's Python API. It:

- watches for new sessions on the profile, draws a fractal for each in a worker process, and sets
  it as that session's background
- serves the panel on `127.0.0.1:47821` (set `CLAUDE_MATRIX_PORT` to change it) and registers it
  as a Toolbelt tool
- exits when iTerm stops answering, so launchd starts a fresh copy

| Path | What |
| --- | --- |
| `profile/profile.json` | the profile, installed as an iTerm Dynamic Profile |
| `claude_matrix/fractals.py` | the background and per-tab fractals |
| `claude_matrix/panel.py` | the panel's data, read from `~/.claude` |
| `panel/index.html` | the panel page |
| `~/Library/Application Support/claude-matrix/` | the drawn images |
| `~/Library/Logs/claude-matrix.log` | errors |

The panel shows workflow runs through the agents they start, not as separate runs.

## Uninstall

```bash
./uninstall.sh
```
