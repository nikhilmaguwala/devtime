"""WakaTime history import.

mode "dump": request a heartbeats data dump, poll until ready, stream-parse the JSON.
mode "daily": fetch /heartbeats?date=D one day at a time (fallback, resumable by cursor).
Inserts are idempotent (unique user/time/entity), so any step can safely re-run.
"""
import base64
import hashlib
import os
import tempfile
import threading
import time
import traceback
from datetime import date, datetime, timedelta, timezone

import httpx
import ijson
from cryptography.fernet import Fernet

from .config import settings
from .db import SessionLocal
from .ingest import HB, store_heartbeats
from .models import ImportJob

API = "https://wakatime.com/api/v1"
_fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(settings.jwt_secret.encode()).digest()))
_running: set[str] = set()
_lock = threading.Lock()


def encrypt(s: str) -> str:
    return _fernet.encrypt(s.encode()).decode()


def decrypt(s: str) -> str:
    return _fernet.decrypt(s.encode()).decode()


def client(key: str) -> httpx.Client:
    auth = base64.b64encode(key.encode()).decode()
    return httpx.Client(base_url=API, headers={"Authorization": f"Basic {auth}"}, timeout=60)


def get(c: httpx.Client, path: str, **params):
    for attempt in range(8):
        r = c.get(path, params=params)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(min(2 ** attempt, 60))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"wakatime unavailable: {path}")


def fetch_profile(key: str) -> dict:
    with client(key) as c:
        return get(c, "/users/current")["data"]


def to_hb(h: dict) -> HB | None:
    try:
        return HB(
            entity=h["entity"], time=float(h["time"]),
            type=h.get("type") or "file", category=h.get("category") or "coding",
            project=h.get("project"), branch=h.get("branch"), language=h.get("language"),
            is_write=bool(h.get("is_write")), lines=h.get("lines"),
            editor=h.get("editor"), machine=h.get("machine") or h.get("machine_name_id"),
        )
    except (KeyError, TypeError, ValueError):
        return None


def save(db, job: ImportJob, raw: list[dict]):
    hbs = [x for x in map(to_hb, raw) if x]
    for i in range(0, len(hbs), 1000):
        chunk = hbs[i:i + 1000]
        store_heartbeats(db, job.user_id, chunk, source="wakatime")
        job.imported += len(chunk)  # processed; insert rowcount is unreliable for multi-row upsert


def is_recent(dump: dict) -> bool:
    """An older export lacks the latest days, so only reuse one made in the last 24 hours."""
    try:
        made = datetime.fromisoformat(dump["created_at"].replace("Z", "+00:00"))
        return datetime.now(timezone.utc) - made < timedelta(days=1)
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def run_dump(db, job: ImportJob, c: httpx.Client):
    if not job.dump_id:
        dumps = get(c, "/users/current/data_dumps")["data"]
        done = [d for d in dumps if d.get("type") == "heartbeats" and d.get("download_url") and is_recent(d)]
        if done:
            job.dump_id = done[0]["id"]
        else:
            r = c.post("/users/current/data_dumps", json={"type": "heartbeats", "email_when_finished": False})
            r.raise_for_status()
            job.dump_id = r.json()["data"]["id"]
        db.commit()
    url = None
    for _ in range(6 * 60 * 4):  # up to 6h
        d = next((x for x in get(c, "/users/current/data_dumps")["data"] if x["id"] == job.dump_id), None)
        if d is None:
            raise RuntimeError("dump vanished")
        if d.get("has_failed"):
            raise RuntimeError("wakatime dump failed")
        if d.get("download_url"):
            url = d["download_url"]
            break
        job.progress = int(d.get("percent_complete") or 0)
        db.commit()
        time.sleep(15)
    if not url:
        raise RuntimeError("dump timeout")
    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "wb") as f, httpx.stream("GET", url, timeout=300, follow_redirects=True) as r:
            r.raise_for_status()
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
        job.progress = 0
        with open(path, "rb") as f:
            for day in ijson.items(f, "days.item", use_float=True):
                save(db, job, day.get("heartbeats", []))
                job.cursor = day.get("date")
                db.commit()
    finally:
        os.unlink(path)


def run_daily(db, job: ImportJob, c: httpx.Client):
    d = date.fromisoformat(job.cursor)
    end = date.fromisoformat(job.end_date)
    while d <= end:
        save(db, job, get(c, "/users/current/heartbeats", date=d.isoformat())["data"])
        d += timedelta(days=1)
        job.cursor = d.isoformat()
        db.commit()
        time.sleep(0.25)


def run(job_id):
    with SessionLocal() as db:
        job = db.get(ImportJob, job_id)
        job.status = "running"
        db.commit()
        try:
            with client(decrypt(job.wakatime_key_enc)) as c:
                if job.mode == "dump":
                    try:
                        run_dump(db, job, c)
                    except Exception:
                        traceback.print_exc()
                        db.rollback()
                        job.mode = "daily"
                        job.cursor = job.start_date
                        db.commit()
                if job.mode == "daily":
                    run_daily(db, job, c)
            job.status = "done"
            job.wakatime_key_enc = None
        except Exception as e:
            db.rollback()
            job.status = "failed"
            job.error = str(e)[:500]
        db.commit()
    with _lock:
        _running.discard(str(job_id))


def start(job_id):
    with _lock:
        if str(job_id) in _running:
            return
        _running.add(str(job_id))
    threading.Thread(target=run, args=(job_id,), daemon=True).start()


def resume_all():
    with SessionLocal() as db:
        for j in db.query(ImportJob).filter(ImportJob.status.in_(["pending", "running"])):
            start(j.id)
