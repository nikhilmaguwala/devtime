import uuid
from datetime import datetime, timezone

from sqlalchemy import (BigInteger, Boolean, DateTime, Float, ForeignKey, Index,
                        Integer, String, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    public_token: Mapped[str | None] = mapped_column(String(64), unique=True)  # read-only stats sharing
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ApiKey(Base):
    __tablename__ = "api_keys"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    prefix: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(80), default="default")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Heartbeat(Base):
    __tablename__ = "heartbeats"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    time: Mapped[float] = mapped_column(Float)  # unix seconds
    entity: Mapped[str] = mapped_column(String(1024))
    type: Mapped[str] = mapped_column(String(16), default="file")
    category: Mapped[str] = mapped_column(String(32), default="coding")
    project: Mapped[str | None] = mapped_column(String(255))
    branch: Mapped[str | None] = mapped_column(String(255))
    language: Mapped[str | None] = mapped_column(String(64))
    editor: Mapped[str | None] = mapped_column(String(64))
    machine: Mapped[str | None] = mapped_column(String(128))
    is_write: Mapped[bool] = mapped_column(Boolean, default=False)
    lines: Mapped[int | None] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(16), default="devtime")  # devtime | wakatime
    __table_args__ = (
        UniqueConstraint("user_id", "time", "entity", name="uq_hb_dedup"),
        Index("ix_hb_user_time", "user_id", "time"),
    )


class AiUsage(Base):
    __tablename__ = "ai_usage"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    time: Mapped[float] = mapped_column(Float)
    provider: Mapped[str] = mapped_column(String(32))  # anthropic, openai, ...
    model: Mapped[str] = mapped_column(String(64))
    tool: Mapped[str | None] = mapped_column(String(64))  # claude-code, cursor, copilot
    project: Mapped[str | None] = mapped_column(String(255))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_tokens: Mapped[int] = mapped_column(Integer, default=0)
    ext_id: Mapped[str | None] = mapped_column(String(128))  # source message id, makes re-sends idempotent
    __table_args__ = (
        Index("ix_ai_user_time", "user_id", "time"),
        UniqueConstraint("user_id", "ext_id", name="uq_ai_ext"),
    )


class ImportJob(Base):
    __tablename__ = "import_jobs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|running|done|failed
    cursor: Mapped[str | None] = mapped_column(String(10))  # last day saved (dump) / next day to fetch (daily)
    start_date: Mapped[str | None] = mapped_column(String(10))
    end_date: Mapped[str | None] = mapped_column(String(10))
    mode: Mapped[str] = mapped_column(String(8), default="dump")  # dump | daily
    dump_id: Mapped[str | None] = mapped_column(String(64))
    progress: Mapped[int] = mapped_column(Integer, default=0)  # dump percent
    wakatime_key_enc: Mapped[str | None] = mapped_column(String(512))  # cleared when job ends
    imported: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
