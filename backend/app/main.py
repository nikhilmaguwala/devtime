from contextlib import asynccontextmanager
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from sqlalchemy import func, select
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from . import importer, models
from .config import settings
from .db import Base, engine, get_db
from .ingest import HB, store_heartbeats
from .security import (api_key_user, check_pw, current_user, hash_pw, make_jwt,
                       new_api_key, sha)

TIMEOUT = 15 * 60  # wakatime default: gaps longer than this are not counted


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)  # TODO: alembic
    with engine.begin() as conn:  # stopgap until alembic: columns added after first release
        for col in ("start_date varchar(10)", "mode varchar(8) DEFAULT 'dump'", "dump_id varchar(64)",
                    "progress integer DEFAULT 0", "wakatime_key_enc varchar(512)"):
            conn.execute(text(f"ALTER TABLE import_jobs ADD COLUMN IF NOT EXISTS {col}"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS public_token varchar(64) UNIQUE"))
        conn.execute(text("ALTER TABLE ai_usage ADD COLUMN IF NOT EXISTS ext_id varchar(128)"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_ai_ext ON ai_usage (user_id, ext_id)"))
    importer.resume_all()
    yield


app = FastAPI(title="DevTime", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_origin_regex=settings.cors_origin_regex, allow_methods=["*"], allow_headers=["*"])


from .profile import router as profile_router  # noqa: E402

app.include_router(profile_router)


@app.get("/health")
def health():
    return {"ok": True}


# ---------- auth ----------
class Cred(BaseModel):
    email: EmailStr
    password: str


@app.post("/auth/register")
def register(c: Cred, db: Session = Depends(get_db)):
    if db.scalar(select(models.User).where(models.User.email == c.email.lower())):
        raise HTTPException(409, "email taken")
    u = models.User(email=c.email.lower(), password_hash=hash_pw(c.password))
    db.add(u)
    db.commit()
    return {"token": make_jwt(u.id)}


@app.post("/auth/login")
def login(c: Cred, db: Session = Depends(get_db)):
    u = db.scalar(select(models.User).where(models.User.email == c.email.lower()))
    if not u or not check_pw(c.password, u.password_hash):
        raise HTTPException(401, "bad credentials")
    return {"token": make_jwt(u.id)}


# ---------- api keys ----------
@app.post("/keys")
def create_key(name: str = "default", u=Depends(current_user), db: Session = Depends(get_db)):
    key = new_api_key()
    db.add(models.ApiKey(user_id=u.id, key_hash=sha(key), prefix=key[:10], name=name))
    db.commit()
    return {"key": key, "note": "shown once"}


@app.get("/keys")
def list_keys(u=Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(models.ApiKey).where(models.ApiKey.user_id == u.id)).all()
    return [{"id": r.id, "name": r.name, "prefix": r.prefix, "last_used_at": r.last_used_at} for r in rows]


# ---------- heartbeats (wakatime-compatible) ----------
@app.post("/api/v1/users/current/heartbeats", status_code=201)
def post_heartbeat(h: HB, u=Depends(api_key_user), db: Session = Depends(get_db)):
    store_heartbeats(db, u.id, [h])
    return {"data": {"entity": h.entity, "time": h.time}}


@app.post("/api/v1/users/current/heartbeats.bulk", status_code=201)
def post_bulk(hs: list[HB], u=Depends(api_key_user), db: Session = Depends(get_db)):
    store_heartbeats(db, u.id, hs)
    return {"responses": [[{}, 201] for _ in hs]}


# ---------- wakatime import ----------
class ImportIn(BaseModel):
    api_key: str


def _job_out(j: models.ImportJob):
    return {"id": j.id, "status": j.status, "mode": j.mode, "imported": j.imported,
            "cursor": j.cursor, "start_date": j.start_date, "end_date": j.end_date,
            "dump_percent": j.progress, "error": j.error, "created_at": j.created_at}


@app.post("/import/wakatime", status_code=202)
def start_import(body: ImportIn, u=Depends(current_user), db: Session = Depends(get_db)):
    active = db.scalar(select(models.ImportJob).where(
        models.ImportJob.user_id == u.id, models.ImportJob.status.in_(["pending", "running"])))
    if active:
        raise HTTPException(409, "import already running")
    key = body.api_key.strip()
    try:
        profile = importer.fetch_profile(key)
    except httpx.HTTPStatusError as e:
        code = e.response.status_code
        if code == 401:
            raise HTTPException(400, "wakatime rejected key")
        raise HTTPException(502, f"wakatime answered with error {code}")
    except Exception as e:
        raise HTTPException(502, f"could not reach wakatime: {type(e).__name__}")
    start = (profile.get("created_at") or "2012-01-01")[:10]
    job = models.ImportJob(user_id=u.id, status="pending", mode="dump", cursor=start, start_date=start,
                           end_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                           wakatime_key_enc=importer.encrypt(key))
    db.add(job)
    db.commit()
    importer.start(job.id)
    return _job_out(job)


@app.get("/import/status")
def import_status(u=Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(models.ImportJob).where(models.ImportJob.user_id == u.id)
                      .order_by(models.ImportJob.created_at.desc()).limit(5)).all()
    return [_job_out(j) for j in rows]


# ---------- AI usage ----------
class AiIn(BaseModel):
    time: float
    provider: str
    model: str
    tool: str | None = None
    project: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_tokens: int = 0
    ext_id: str | None = None


@app.post("/api/v1/ai-usage", status_code=201)
def post_ai(items: list[AiIn], u=Depends(api_key_user), db: Session = Depends(get_db)):
    keyed = {i.ext_id: i for i in items if i.ext_id}  # last wins within a batch
    plain = [i for i in items if not i.ext_id]
    if keyed:
        stmt = pg_insert(models.AiUsage).values(
            [dict(user_id=u.id, **i.model_dump()) for i in keyed.values()])
        stmt = stmt.on_conflict_do_update(
            index_elements=["user_id", "ext_id"],
            set_={c: stmt.excluded[c] for c in ("time", "model", "input_tokens", "output_tokens", "cache_tokens")})
        db.execute(stmt)
    db.add_all([models.AiUsage(user_id=u.id, **i.model_dump()) for i in plain])
    db.commit()
    return {"count": len(items)}


# ---------- stats ----------
@app.get("/stats/summary")
def summary(days: int = 7, tz: str = "UTC", u=Depends(current_user), db: Session = Depends(get_db)):
    return compute_summary(db, u.id, days, tz)


def daypart(hour: int) -> str:
    return "Morning" if 6 <= hour < 12 else "Daytime" if 12 <= hour < 18 else "Evening" if 18 <= hour < 24 else "Night"


STATS_SQL = text("""
WITH h AS (
  SELECT time, project, language,
         time - LAG(time) OVER (ORDER BY time) AS d
  FROM heartbeats
  WHERE user_id = :uid AND time >= :since
), x AS (
  SELECT COALESCE(NULLIF(project, ''), 'unknown') AS project,
         COALESCE(NULLIF(language, ''), 'unknown') AS language,
         LEAST(d, :timeout) AS d,
         to_timestamp(time) AT TIME ZONE :tz AS lt
  FROM h WHERE d IS NOT NULL
)
SELECT to_char(lt, 'YYYY-MM-DD') AS day,
       extract(dow FROM lt)::int AS dow,
       extract(hour FROM lt)::int AS hr,
       project, language,
       sum(d) AS secs, count(*) AS n
FROM x
GROUP BY GROUPING SETS ((to_char(lt, 'YYYY-MM-DD')), (extract(dow FROM lt)::int), (extract(hour FROM lt)::int), (project), (language))
""")
DOW = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def compute_summary(db: Session, user_id, days: int, tz: str = "UTC"):
    """Aggregates in Postgres (window function + grouping sets): ~1s for 250k heartbeats instead of a Python loop."""
    try:
        ZoneInfo(tz)
    except Exception:
        tz = "UTC"
    since = 0 if days <= 0 else datetime.now(timezone.utc).timestamp() - days * 86400  # days<=0: all time
    rows = db.execute(STATS_SQL, {"uid": user_id, "since": since, "timeout": TIMEOUT, "tz": tz}).all()
    by_proj: dict = {}
    by_lang: dict = {}
    by_day: dict = {}
    by_wd: dict = {}
    by_dp: dict = {}
    n_wd: dict = {}  # heartbeat counts, used by the portfolio payload
    n_dp: dict = {}
    for day, dow, hr, proj, lang, secs, n in rows:
        secs = float(secs)
        if day is not None:
            by_day[day] = secs
        elif dow is not None:
            by_wd[DOW[dow]] = secs
            n_wd[DOW[dow]] = n
        elif hr is not None:
            dp = daypart(hr)
            by_dp[dp] = by_dp.get(dp, 0) + secs
            n_dp[dp] = n_dp.get(dp, 0) + n
        elif proj is not None:
            by_proj[proj] = secs
        elif lang is not None:
            by_lang[lang] = secs
    total = sum(by_day.values())
    ai = db.execute(
        select(models.AiUsage.model, func.sum(models.AiUsage.input_tokens), func.sum(models.AiUsage.output_tokens))
        .where(models.AiUsage.user_id == user_id, models.AiUsage.time >= since)
        .group_by(models.AiUsage.model)
    ).all()
    return {
        "total_seconds": total,
        "projects": by_proj,
        "languages": by_lang,
        "days": by_day,
        "weekdays": by_wd,
        "dayparts": by_dp,
        "weekdays_count": n_wd,
        "dayparts_count": n_dp,
        "ai": [{"model": m, "input": int(i or 0), "output": int(o or 0)} for m, i, o in ai],
    }


# ---------- status bar (wakatime-compatible) ----------
TODAY_SQL = text("""
WITH h AS (
  SELECT time, COALESCE(NULLIF(project, ''), 'unknown') AS project,
         time - LAG(time) OVER (ORDER BY time) AS d
  FROM heartbeats
  WHERE user_id = :uid AND time >= :since
)
SELECT project, sum(LEAST(d, :timeout)) AS secs
FROM h WHERE d IS NOT NULL
GROUP BY project
""")


def _fmt(secs: float) -> str:
    m = int(secs // 60)
    h, m = divmod(m, 60)
    return f"{h} hr{'s' if h != 1 else ''} {m} min{'s' if m != 1 else ''}" if h else f"{m} min{'s' if m != 1 else ''}"


def _digital(secs: float) -> str:
    m = int(secs // 60)
    return f"{m // 60}:{m % 60:02d}"


@app.get("/api/v1/users/current/status_bar/today")
def status_bar_today(tz: str | None = None, timezone_header: str | None = Header(None, alias="TimeZone"),
                     u=Depends(api_key_user), db: Session = Depends(get_db)):
    """Today's time for editor and menu-bar status bars. Same shape as WakaTime, API-key auth."""
    name = tz or timezone_header or "UTC"
    try:
        zone = ZoneInfo(name)
    except Exception:
        name, zone = "UTC", ZoneInfo("UTC")
    start = datetime.now(zone).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = db.execute(TODAY_SQL, {"uid": u.id, "since": start.timestamp(), "timeout": TIMEOUT}).all()
    projects = sorted(({"name": p, "total_seconds": float(s), "text": _fmt(float(s)), "digital": _digital(float(s))}
                       for p, s in rows), key=lambda p: -p["total_seconds"])
    total = sum(p["total_seconds"] for p in projects)
    grand = {"total_seconds": total, "text": _fmt(total), "digital": _digital(total),
             "hours": int(total // 3600), "minutes": int(total % 3600 // 60)}
    return {"data": {"grand_total": grand,
                     "categories": [{"name": "Coding", **grand}] if total else [],
                     "projects": projects,
                     "range": {"date": start.strftime("%Y-%m-%d"), "timezone": name}}}
