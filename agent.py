# /// script
# requires-python = ">=3.11"
# dependencies = ["iterm2", "numpy", "pillow"]
# ///
"""The Claude Matrix agent: one process, one iTerm connection.

- Draws a random fractal background for every new session on the Claude Matrix profile.
- Serves the Claude Live panel and registers it in iTerm's Toolbelt.
- Opens the panel when Claude Code starts in the tab in front of you.

launchd keeps it running (see launchd/agent.plist). It exits when iTerm stops answering,
and launchd starts a fresh copy.
"""
import asyncio
import os
import time
from concurrent.futures import ProcessPoolExecutor

import iterm2

from claude_matrix.fractals import render_tab
from claude_matrix.panel import serve

PROFILE_GUID = "C1A0DE00-0000-4000-8000-00000000C1A0"
DATA = os.path.expanduser("~/Library/Application Support/claude-matrix")
TABS = os.path.join(DATA, "tabs")
KEEP = 30  # newest tab images to keep on disk
PORT = int(os.environ.get("CLAUDE_MATRIX_PORT", "47821"))
AUTO_PANEL = os.environ.get("CLAUDE_MATRIX_AUTO_PANEL", "1") != "0"


def prune() -> None:
    files = sorted((os.path.join(TABS, n) for n in os.listdir(TABS)), key=os.path.getmtime, reverse=True)
    for old in files[KEEP:]:
        os.remove(old)


async def main(connection: iterm2.Connection) -> None:
    os.makedirs(TABS, exist_ok=True)
    app = await iterm2.async_get_app(connection)
    loop = asyncio.get_running_loop()
    pool = ProcessPoolExecutor(max_workers=2)

    await iterm2.tool.async_register_web_view_tool(
        connection, "Claude", "com.claude-matrix.panel", False, f"http://127.0.0.1:{PORT}/"
    )

    async def on_session(session_id: str) -> None:
        session = app.get_session_by_id(session_id)
        if session is None:
            return
        profile = await session.async_get_profile()
        if profile.original_guid != PROFILE_GUID and profile.guid != PROFILE_GUID:
            return
        if (profile.background_image_location or "").startswith(TABS):
            return  # already has its own fractal, e.g. after a restart
        path = os.path.join(TABS, f"{int(time.time() * 1000)}.png")
        await loop.run_in_executor(pool, render_tab, path)
        change = iterm2.LocalWriteOnlyProfile()
        change.set_background_image_location(path)
        try:
            await session.async_set_profile_properties(change)
        except Exception:
            pass  # tab closed while drawing
        await loop.run_in_executor(None, prune)

    # This call watches for new sessions forever, so it runs as a task beside the loop below
    new_sessions = asyncio.create_task(
        iterm2.EachSessionOnceMonitor.async_foreach_session_create_task(app, on_session)
    )

    async def runs_claude(session: iterm2.Session) -> bool:
        command = await session.async_get_variable("commandLine") or ""
        return os.path.basename(command.split(" ")[0]) == "claude"

    async def reveal_panel() -> None:
        state = await iterm2.MainMenu.async_get_menu_item_state(connection, "Show Toolbelt")
        if not state.checked:
            await iterm2.MainMenu.async_select_menu_item(connection, "Show Toolbelt")
        await iterm2.tool.async_register_web_view_tool(
            connection, "Claude", "com.claude-matrix.panel", True, f"http://127.0.0.1:{PORT}/"
        )

    # Sessions whose Claude run already opened the panel. Each new run opens it once, so closing
    # the Toolbelt by hand sticks until Claude starts again.
    revealed: set[str] = set()

    async def watch_claude() -> None:
        for session_id in list(revealed):
            session = app.get_session_by_id(session_id)
            if session is None or not await runs_claude(session):
                revealed.discard(session_id)
        window = app.current_terminal_window
        if window is None or window.current_tab is None:
            return
        for session in window.current_tab.sessions:
            if session.session_id not in revealed and await runs_claude(session):
                revealed.add(session.session_id)
                await reveal_panel()

    # The app object does not follow tab switches or new tabs by itself, so refresh it each tick.
    # The refresh doubles as a health check: a dropped connection does not end the monitor, so
    # exit when iTerm stops answering and let launchd start a fresh copy.
    while True:
        await asyncio.sleep(2)
        if new_sessions.done():
            os._exit(1)  # the session monitor died with the connection
        try:
            await asyncio.wait_for(app.async_refresh(), timeout=10)
            if AUTO_PANEL:
                await asyncio.wait_for(app.async_refresh_focus(), timeout=10)
                await asyncio.wait_for(watch_claude(), timeout=10)
        except Exception:
            os._exit(1)


if __name__ == "__main__":
    serve(PORT)
    iterm2.run_forever(main, retry=True)
