import base64
import hashlib
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import ApiKey, User, now


def hash_pw(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt()).decode()


def check_pw(pw: str, h: str) -> bool:
    return bcrypt.checkpw(pw.encode()[:72], h.encode())


def make_jwt(user_id: uuid.UUID) -> str:
    exp = datetime.now(timezone.utc) + timedelta(days=30)
    return jwt.encode({"sub": str(user_id), "exp": exp}, settings.jwt_secret, "HS256")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def new_api_key() -> str:
    # waka_<uuid> format so unmodified wakatime-cli accepts it
    return f"waka_{uuid.uuid4()}"


def current_user(authorization: str = Header(None), db: Session = Depends(get_db)) -> User:
    """Dashboard auth: Bearer JWT."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "missing bearer token")
    try:
        sub = jwt.decode(authorization[7:], settings.jwt_secret, ["HS256"])["sub"]
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token")
    user = db.get(User, uuid.UUID(sub))
    if not user:
        raise HTTPException(401, "unknown user")
    return user


def api_key_user(authorization: str = Header(None), db: Session = Depends(get_db)) -> User:
    """Tracker auth: wakatime-style `Basic base64(key)` or `Bearer key`."""
    if not authorization:
        raise HTTPException(401, "missing api key")
    scheme, _, val = authorization.partition(" ")
    key = val
    if scheme.lower() == "basic":
        try:
            key = base64.b64decode(val).decode().split(":")[0]
        except Exception:
            raise HTTPException(401, "bad basic auth")
    row = db.scalar(select(ApiKey).where(ApiKey.key_hash == sha(key)))
    if not row:
        raise HTTPException(401, "invalid api key")
    row.last_used_at = now()
    user = db.get(User, row.user_id)
    db.commit()
    return user
