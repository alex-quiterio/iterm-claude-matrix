"""Live Claude Code data for the Toolbelt panel, read from Claude Code's local files under ~/.claude:
  sessions/<pid>.json                       the sessions that are open now
  projects/<dir>/<session>.jsonl            each session's transcript
  projects/<dir>/<session>/subagents/*      the agents a session started
"""
import datetime as dt
import glob
import json
import os
import threading
from collections import Counter, defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "panel", "index.html")
CLAUDE = os.path.expanduser("~/.claude")
LOCK = threading.Lock()


class Transcript:
    """Reads a transcript incrementally and keeps what the panel shows."""

    def __init__(self, path: str):
        self.path = path
        self.offset = 0
        self.seen_ids: set[str] = set()
        self.title = None
        self.branch = None
        self.cwd = None
        self.model = None
        self.context = 0
        self.last_tool = None
        self.last_at = None
        self.today = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "turns": 0}
        self.hours = [0] * 24
        self.tools = Counter()

    def update(self, day: dt.date) -> None:
        size = os.path.getsize(self.path)
        if size < self.offset:
            self.__init__(self.path)
        if size == self.offset:
            return
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            chunk = f.read()
        end = chunk.rfind(b"\n") + 1
        self.offset += end
        for raw in chunk[:end].splitlines():
            try:
                self.read_line(json.loads(raw), day)
            except (ValueError, KeyError, TypeError):
                continue

    def read_line(self, d: dict, day: dt.date) -> None:
        kind = d.get("type")
        if kind == "ai-title":
            self.title = d.get("aiTitle") or self.title
            return
        self.branch = d.get("gitBranch") or self.branch
        self.cwd = d.get("cwd") or self.cwd
        if kind != "assistant":
            return
        msg = d["message"]
        when = dt.datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).astimezone()
        self.last_at = when.isoformat()
        self.model = d.get("requestedModel") or msg.get("model") or self.model
        for block in msg.get("content") or []:
            if block.get("type") == "tool_use":
                self.last_tool = block.get("name")
                if when.date() == day:
                    self.tools[block.get("name")] += 1
        usage = msg.get("usage")
        mid = msg.get("id")
        if not usage or mid in self.seen_ids:
            return
        self.seen_ids.add(mid)
        prompt = (
            usage.get("input_tokens", 0)
            + usage.get("cache_read_input_tokens", 0)
            + usage.get("cache_creation_input_tokens", 0)
        )
        self.context = prompt + usage.get("output_tokens", 0)
        if when.date() != day:
            return
        self.today["input"] += usage.get("input_tokens", 0)
        self.today["output"] += usage.get("output_tokens", 0)
        self.today["cache_read"] += usage.get("cache_read_input_tokens", 0)
        self.today["cache_write"] += usage.get("cache_creation_input_tokens", 0)
        self.today["turns"] += 1
        self.hours[when.hour] += usage.get("output_tokens", 0)


class State:
    def __init__(self):
        self.day = dt.date.today()
        self.files: dict[str, Transcript] = {}

    def transcript(self, path: str) -> Transcript:
        if path not in self.files:
            self.files[path] = Transcript(path)
        t = self.files[path]
        t.update(self.day)
        return t

    def snapshot(self) -> dict:
        if dt.date.today() != self.day:
            self.__init__()
        midnight = dt.datetime.combine(self.day, dt.time()).timestamp()

        paths = [
            p
            for p in glob.glob(f"{CLAUDE}/projects/*/*.jsonl")
            + glob.glob(f"{CLAUDE}/projects/*/*/subagents/*.jsonl")
            if os.path.getmtime(p) >= midnight
        ]
        totals = Counter()
        hours = [0] * 24
        tools = Counter()
        for p in paths:
            t = self.transcript(p)
            totals.update(t.today)
            hours = [a + b for a, b in zip(hours, t.hours)]
            tools.update(t.tools)

        return {
            "now": dt.datetime.now().astimezone().isoformat(),
            "sessions": self.live_sessions(),
            "totals": dict(totals),
            "sessionsToday": sum(1 for p in paths if "/subagents/" not in p),
            "hours": hours,
            "tools": tools.most_common(8),
            "agents": self.agents(),
        }

    def live_sessions(self) -> list[dict]:
        out = []
        for meta_path in glob.glob(f"{CLAUDE}/sessions/*.json"):
            try:
                meta = json.load(open(meta_path))
                os.kill(meta["pid"], 0)
            except (OSError, ValueError, KeyError):
                continue
            found = glob.glob(f"{CLAUDE}/projects/*/{meta['sessionId']}.jsonl")
            t = self.transcript(found[0]) if found else None
            model = (t.model if t else None) or ""
            out.append(
                {
                    "name": meta.get("name"),
                    "status": meta.get("status"),
                    "project": os.path.basename(meta.get("cwd", "")),
                    "branch": t.branch if t else None,
                    "title": t.title if t else None,
                    "model": model,
                    "context": t.context if t else 0,
                    "window": 1_000_000 if "[1m]" in model or (t and t.context > 200_000) else 200_000,
                    "lastTool": t.last_tool if t else None,
                    "lastAt": t.last_at if t else None,
                    "output": t.today["output"] if t else 0,
                    "updatedAt": meta.get("statusUpdatedAt") or meta.get("updatedAt"),
                }
            )
        return sorted(out, key=lambda s: s["updatedAt"] or 0, reverse=True)

    def agents(self) -> list[dict]:
        metas = glob.glob(f"{CLAUDE}/projects/*/*/subagents/*.meta.json")
        metas = sorted(metas, key=os.path.getmtime, reverse=True)[:14]
        out = []
        for path in metas:
            try:
                meta = json.load(open(path))
            except ValueError:
                continue
            transcript = path.replace(".meta.json", ".jsonl")
            mtime = os.path.getmtime(transcript if os.path.exists(transcript) else path)
            out.append(
                {
                    "type": meta.get("agentType"),
                    "description": meta.get("description"),
                    "model": meta.get("model"),
                    "finished": bool(meta.get("finished")),
                    "at": dt.datetime.fromtimestamp(mtime).astimezone().isoformat(),
                }
            )
        return out


STATE = State()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/state"):
            with LOCK:
                body = json.dumps(STATE.snapshot()).encode()
            kind = "application/json"
        else:
            body = open(PAGE, "rb").read()
            kind = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass  # the page closed before the reply arrived

    def log_message(self, *args):
        pass


def serve(port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
