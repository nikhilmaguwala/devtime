#!/usr/bin/env python3
"""Send Claude Code token usage to DevTime. Stdlib only.

Reads ~/.claude/projects/**/*.jsonl, dedupes streamed messages by message id
(keeping the final usage), POSTs to {api_url}/ai-usage. Safe to re-run: server
upserts by message id, and unchanged files are skipped via a local state file.

Config, first found wins: env DEVTIME_API_URL / DEVTIME_API_KEY, ~/.devtime/config.cfg,
~/.wakatime.cfg ([settings] api_url, api_key).
"""
import argparse
import base64
import configparser
import json
import os
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

STATE = Path.home() / ".devtime" / "ai_state.json"
BATCH = 500


def load_config():
    url, key = os.getenv("DEVTIME_API_URL"), os.getenv("DEVTIME_API_KEY")
    cfg = configparser.ConfigParser()
    own = Path.home() / ".devtime" / "config.cfg"
    cfg.read(own if own.exists() else Path.home() / ".wakatime.cfg")
    s = cfg["settings"] if cfg.has_section("settings") else {}
    url = url or s.get("api_url")
    key = key or s.get("api_key")
    if not url or not key:
        sys.exit("set DEVTIME_API_URL and DEVTIME_API_KEY (or api_url/api_key in ~/.wakatime.cfg)")
    return url.rstrip("/"), key


def parse_file(path: Path) -> list[dict]:
    """One record per assistant message id; later lines carry the final token counts."""
    msgs: dict[str, dict] = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"usage"' not in line:
                continue
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            m = e.get("message") or {}
            u = m.get("usage")
            if e.get("type") != "assistant" or not u or not m.get("id"):
                continue
            model = m.get("model") or ""
            if model.startswith("<") or model == "synthetic":
                continue
            try:
                ts = datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp()
            except (KeyError, ValueError):
                continue
            rec = {
                "ext_id": m["id"],
                "time": ts,
                "provider": "anthropic",
                "model": model,
                "tool": "claude-code",
                "project": os.path.basename((e.get("cwd") or "").replace("\\", "/").rstrip("/")) or None,
                "input_tokens": u.get("input_tokens") or 0,
                "output_tokens": u.get("output_tokens") or 0,
                "cache_tokens": (u.get("cache_creation_input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0),
            }
            old = msgs.get(m["id"])
            if old is None or rec["output_tokens"] >= old["output_tokens"]:
                msgs[m["id"]] = rec
    return list(msgs.values())


def post(url, key, items):
    auth = base64.b64encode(key.encode()).decode()
    req = urllib.request.Request(
        f"{url}/ai-usage", data=json.dumps(items).encode(), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        r.read()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", default=str(Path.home() / ".claude" / "projects"))
    ap.add_argument("--dry-run", action="store_true", help="parse and print totals, send nothing")
    ap.add_argument("--full", action="store_true", help="ignore state, resend everything")
    a = ap.parse_args()

    url, key = (None, None) if a.dry_run else load_config()
    state = {} if a.full or not STATE.exists() else json.loads(STATE.read_text())
    files = sorted(Path(a.dir).rglob("*.jsonl"))
    batch, sent, tin, tout, tcache, skipped = [], 0, 0, 0, 0, 0
    new_state = dict(state)

    def flush():
        nonlocal batch, sent
        if batch and not a.dry_run:
            post(url, key, batch)
        sent += len(batch)
        batch = []

    for p in files:
        sig = f"{p.stat().st_mtime_ns}:{p.stat().st_size}"
        if state.get(str(p)) == sig:
            skipped += 1
            continue
        for rec in parse_file(p):
            tin += rec["input_tokens"]; tout += rec["output_tokens"]; tcache += rec["cache_tokens"]
            batch.append(rec)
            if len(batch) >= BATCH:
                flush()
        new_state[str(p)] = sig
    flush()
    if not a.dry_run:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(new_state))
    print(f"files={len(files)} skipped={skipped} messages={sent} input={tin:,} output={tout:,} cache={tcache:,}"
          + (" (dry run)" if a.dry_run else ""))


if __name__ == "__main__":
    main()
