# /// script
# requires-python = ">=3.11"
# dependencies = ["iterm2", "numpy", "pillow"]
# ///
"""The Claude Matrix agent: one process, one iTerm connection.

- Draws a random fractal background for every new session on the Claude Matrix profile.
- Serves the Claude Live panel and registers it in iTerm's Toolbelt.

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

    await iterm2.EachSessionOnceMonitor.async_foreach_session_create_task(app, on_session)

    # A dropped connection does not end the monitor, so check that iTerm still answers.
    while True:
        await asyncio.sleep(20)
        try:
            await asyncio.wait_for(app.async_refresh(), timeout=10)
        except Exception:
            os._exit(1)


if __name__ == "__main__":
    serve(PORT)
    iterm2.run_forever(main, retry=True)
