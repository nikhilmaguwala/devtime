"""Public, token-gated read-only stats for GitHub profile READMEs."""
import secrets
import threading
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import cards, models
from .db import get_db
from .security import current_user

router = APIRouter()


def _dur(s: float) -> str:
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h} hrs {m} mins" if h else f"{m} mins"


def _n(n: int) -> str:
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.1f}k" if n >= 1e3 else str(n)


def _bars(data: dict, total: float, limit: int, width: int = 25) -> str:
    rows = sorted(data.items(), key=lambda kv: -kv[1])[:limit]
    out = []
    for name, v in rows:
        pct = v / total * 100 if total else 0
        fill = round(pct / 100 * width)
        out.append(f"{name[:22]:<22} {_dur(v):<14} {'█' * fill}{'░' * (width - fill)} {pct:5.1f} %")
    return "\n".join(out)


DAYPART_EMOJI = {"Morning": "🌞", "Daytime": "🌆", "Evening": "🌃", "Night": "🌙"}


def _named_bars(data: dict, order: list[str], emoji: dict | None = None) -> str:
    total = sum(data.get(k, 0) for k in order) or 1
    lines = []
    for k in order:
        v = data.get(k, 0)
        pct = v / total * 100
        fill = round(pct / 100 * 25)
        label = f"{emoji[k]} {k}" if emoji else k
        lines.append(f"{label:<14}{_dur(v):<19}{'█' * fill}{'░' * (25 - fill)}   {pct:05.2f} %")
    return "\n".join(lines)


def render_markdown(s: dict, days: int, show_projects: bool, tz: str = "UTC") -> str:
    """Text section in the style of waka-readme-stats (time of day, weekday, languages)."""
    from datetime import datetime, timezone
    span = "all time" if days <= 0 else f"last {days} days"
    dp_order = ["Morning", "Daytime", "Evening", "Night"]
    wd_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    top_dp = max(dp_order, key=lambda k: s["dayparts"].get(k, 0))
    top_wd = max(wd_order, key=lambda k: s["weekdays"].get(k, 0))
    bird = {"Morning": "an Early 🐤", "Night": "a Night 🦉"}.get(top_dp, f"a {top_dp} 🐦")
    langs = {k: v for k, v in s["languages"].items() if k != "unknown"}
    parts = [
        f"**I'm {bird}** ({span})", "", "```text", _named_bars(s["dayparts"], dp_order, DAYPART_EMOJI), "```",
        f"📅 **I'm Most Productive on {top_wd}**", "", "```text", _named_bars(s["weekdays"], wd_order), "```",
        "", f"📊 **I Spent My Time On** ({span}: {_dur(s['total_seconds'])})", "", "```text",
        f"🕑︎ Time Zone: {tz}", "",
        _bars(langs, sum(langs.values()), 8) if langs else "No data yet", "```",
    ]
    if show_projects:
        parts += ["", "💼 **Projects**", "", "```text", _bars(s["projects"], s["total_seconds"], 6), "```"]
    ai = s["ai"]
    if ai:
        parts += ["", "🤖 **AI Usage (tokens)**", "", "```text"]
        for a in sorted(ai, key=lambda a: -(a["input"] + a["output"]))[:5]:
            parts.append(f"{a['model'][:28]:<28} {_n(a['input']):>7} in {_n(a['output']):>7} out")
        parts.append("```")
    parts += ["", f" Last Updated on {datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M:%S')} UTC"]
    return "\n".join(parts) + "\n"


@router.post("/profile/token")
def rotate_token(u=Depends(current_user), db: Session = Depends(get_db)):
    u.public_token = secrets.token_urlsafe(24)
    db.add(u)
    db.commit()
    return {"token": u.public_token}


@router.delete("/profile/token")
def revoke_token(u=Depends(current_user), db: Session = Depends(get_db)):
    u.public_token = None
    db.add(u)
    db.commit()
    return {"ok": True}


@router.get("/profile/token")
def get_token(u=Depends(current_user)):
    return {"token": u.public_token}


def _user_by_token(db: Session, token: str) -> models.User:
    u = db.scalar(select(models.User).where(models.User.public_token == token))
    if not u:
        raise HTTPException(404, "not found")
    return u


@router.get("/public/{token}/stats")
def public_stats(token: str, days: int = 0, tz: str = "UTC", db: Session = Depends(get_db)):
    from .main import compute_summary
    u = _user_by_token(db, token)
    s = cached_summary(db, u.id, clamp_days(days), tz)
    return {k: v for k, v in s.items() if k != "projects"}  # project names may be private


def clamp_days(days: int) -> int:
    return 0 if days <= 0 else min(days, 3650)  # 0 = all time


_cache: dict = {}
_refreshing: set = set()
FRESH_TTL = 900  # serve as is
STALE_TTL = 86400  # serve instantly, refresh in the background


def _refresh(key, user_id, days: int, tz: str):
    from .db import SessionLocal
    from .main import compute_summary
    try:
        with SessionLocal() as db:
            _cache[key] = (time.time(), compute_summary(db, user_id, days, tz))
    finally:
        _refreshing.discard(key)


def cached_summary(db: Session, user_id, days: int, tz: str) -> dict:
    """README images must answer in a few seconds or GitHub drops them: stale-while-revalidate."""
    from .main import compute_summary
    key = (str(user_id), days, tz)
    hit = _cache.get(key)
    if hit:
        age = time.time() - hit[0]
        if age < FRESH_TTL:
            return hit[1]
        if age < STALE_TTL:
            if key not in _refreshing:
                _refreshing.add(key)
                threading.Thread(target=_refresh, args=(key, user_id, days, tz), daemon=True).start()
            return hit[1]
    s = compute_summary(db, user_id, days, tz)
    _cache[key] = (time.time(), s)
    return s


@router.get("/public/{token}/card/{kind}.svg")
def public_card(token: str, kind: str, days: int = 0, tz: str = "UTC", theme: str = "dark",
                db: Session = Depends(get_db)):
    if kind not in cards.CARDS:
        raise HTTPException(404, "unknown card")
    u = _user_by_token(db, token)
    days = 365 if kind == "heatmap" else clamp_days(days)
    s = cached_summary(db, u.id, days, tz)
    svg = cards.CARDS[kind](s, days, cards.THEMES.get(theme, cards.THEMES["dark"]))
    return Response(svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=21600"})


@router.get("/public/{token}/readme.md", response_class=PlainTextResponse)
def public_readme(token: str, days: int = 0, projects: bool = False, tz: str = "UTC",
                  db: Session = Depends(get_db)):
    u = _user_by_token(db, token)
    days = clamp_days(days)
    return render_markdown(cached_summary(db, u.id, days, tz), days, projects, tz)


@router.get("/public/{token}/portfolio.json")
def public_portfolio(token: str, tz: str = "UTC", db: Session = Depends(get_db)):
    """All-time payload for nikhil-portfolio-ai /api/stats/ingest (field names follow its schema)."""
    from datetime import datetime, timezone
    u = _user_by_token(db, token)
    s = cached_summary(db, u.id, 0, tz)
    dp_order = ["Morning", "Daytime", "Evening", "Night"]
    wd_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    dp, wd = s["dayparts_count"], s["weekdays_count"]
    tot_dp, tot_wd = sum(dp.values()) or 1, sum(wd.values()) or 1
    night = max(dp_order, key=lambda k: dp.get(k, 0)) == "Night"
    return {
        "productivity_label": "night_owl" if night else "early_bird",
        "productivity_text": "I'm a Night 🦉" if night else "I'm an Early 🐤",
        "timezone": tz,
        "most_productive_day": max(wd_order, key=lambda k: wd.get(k, 0)),
        "total_commits": sum(dp.values()),
        "commits_by_time": [{"label": k, "emoji": DAYPART_EMOJI[k], "commits": dp.get(k, 0),
                             "percent": round(dp.get(k, 0) / tot_dp * 100, 2)} for k in dp_order],
        "commits_by_day": [{"label": k, "commits": wd.get(k, 0),
                            "percent": round(wd.get(k, 0) / tot_wd * 100, 2)} for k in wd_order],
        "source_updated_at": datetime.now(timezone.utc).isoformat(),
    }
