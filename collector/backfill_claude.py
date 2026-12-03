#!/usr/bin/env python3
"""Rebuild coding-time heartbeats from local Claude Code transcripts. Stdlib only.

Uses only timestamps that are in the logs. At most one heartbeat per file per 2 minutes.
Rows are tagged machine=claude-backfill. Safe to re-run: the server ignores duplicates.

    python3 backfill_claude.py --since 2026-10-28 --dry-run
"""
import argparse
import base64
import json
import os
import urllib.request
from datetime import datetime
from pathlib import Path

from devtime_ai import load_config

MACHINE = "claude-backfill"
SPACING = 120
TIMEOUT = 15 * 60  # same cap the server applies between heartbeats
LANGS = {".py": "Python", ".js": "JavaScript", ".jsx": "JSX", ".ts": "TypeScript", ".tsx": "TSX",
         ".md": "Markdown", ".json": "JSON", ".yml": "YAML", ".yaml": "YAML", ".css": "CSS",
         ".scss": "SCSS", ".html": "HTML", ".sql": "SQL", ".sh": "Shell Script", ".prisma": "Prisma",
         ".java": "Java", ".go": "Go", ".rs": "Rust", ".swift": "Swift", ".kt": "Kotlin"}


def events(path: Path, since: float):
    """Yield (time, entity, type, project, branch, is_write) for each timestamped message."""
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                e = json.loads(line)
                if e.get("type") not in ("user", "assistant"):
                    continue
                ts = datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp()
            except (json.JSONDecodeError, KeyError, ValueError, AttributeError):
                continue
            cwd = (e.get("cwd") or "").replace("\\", "/").rstrip("/")
            if ts < since or not cwd:
                continue
            entity, kind, write = cwd, "app", False
            content = (e.get("message") or {}).get("content")
            for c in content if isinstance(content, list) else []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    fp = (c.get("input") or {}).get("file_path")
                    if fp:
                        entity, kind, write = fp, "file", c.get("name") in ("Edit", "Write")
            yield ts, entity, kind, os.path.basename(cwd), e.get("gitBranch") or None, write


def build(root: Path, since: float) -> list[dict]:
    found = sorted(ev for p in root.rglob("*.jsonl") for ev in events(p, since))
    last: dict[str, float] = {}
    out = []
    for ts, entity, kind, project, branch, write in found:
        if ts - last.get(entity, 0) < SPACING:
            continue
        last[entity] = ts
        out.append({"time": ts, "entity": entity[:1024], "type": kind, "category": "ai coding",
                    "project": project, "branch": branch, "is_write": write,
                    "language": LANGS.get(os.path.splitext(entity)[1].lower()) if kind == "file" else None,
                    "editor": "claude-code", "machine": MACHINE})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", required=True, help="first day to rebuild, YYYY-MM-DD, local time")
    ap.add_argument("--dir", default=str(Path.home() / ".claude" / "projects"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    hbs = build(Path(a.dir), datetime.fromisoformat(a.since).timestamp())
    days: dict[str, float] = {}
    for prev, cur in zip(hbs, hbs[1:]):
        day = datetime.fromtimestamp(cur["time"]).strftime("%Y-%m-%d")
        days[day] = days.get(day, 0) + min(cur["time"] - prev["time"], TIMEOUT)
    for d in sorted(days):
        print(d, f"{days[d] / 3600:5.1f} h")
    print(f"heartbeats={len(hbs)} days={len(days)} hours={sum(days.values()) / 3600:.1f}")
    if a.dry_run:
        return
    url, key = load_config()
    auth = base64.b64encode(key.encode()).decode()
    for i in range(0, len(hbs), 500):
        req = urllib.request.Request(
            f"{url}/users/current/heartbeats.bulk", data=json.dumps(hbs[i:i + 500]).encode(), method="POST",
            headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"})
        urllib.request.urlopen(req, timeout=120).close()
        print("sent", min(i + 500, len(hbs)))


if __name__ == "__main__":
    main()
