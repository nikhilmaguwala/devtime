"""Public, token-gated read-only stats for GitHub profile READMEs."""
import secrets

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models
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


def render_markdown(s: dict, days: int, show_projects: bool) -> str:
    total = s["total_seconds"]
    langs = {k: v for k, v in s["languages"].items() if k != "unknown"}
    parts = [f"**Last {days} days** · total coding time: **{_dur(total)}**", ""]
    if langs:
        parts += ["Languages", "```text", _bars(langs, sum(langs.values()), 6), "```", ""]
    if show_projects:
        parts += ["Projects", "```text", _bars(s["projects"], total, 6), "```", ""]
    ai = s["ai"]
    if ai:
        parts += ["AI usage (tokens)", "```text"]
        for a in sorted(ai, key=lambda a: -(a["input"] + a["output"]))[:5]:
            parts.append(f"{a['model'][:28]:<28} {_n(a['input']):>7} in {_n(a['output']):>7} out")
        parts.append("```")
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
def public_stats(token: str, days: int = 7, db: Session = Depends(get_db)):
    from .main import compute_summary
    u = _user_by_token(db, token)
    s = compute_summary(db, u.id, min(max(days, 1), 365))
    s.pop("projects")  # project names may be private
    return s


@router.get("/public/{token}/readme.md", response_class=PlainTextResponse)
def public_readme(token: str, days: int = 7, projects: bool = False, db: Session = Depends(get_db)):
    from .main import compute_summary
    u = _user_by_token(db, token)
    days = min(max(days, 1), 365)
    return render_markdown(compute_summary(db, u.id, days), days, projects)
