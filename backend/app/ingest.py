from pydantic import BaseModel
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import models


class HB(BaseModel):
    entity: str
    time: float
    type: str = "file"
    category: str = "coding"
    project: str | None = None
    branch: str | None = None
    language: str | None = None
    is_write: bool = False
    lines: int | None = None
    editor: str | None = None
    machine: str | None = None


def store_heartbeats(db: Session, user_id, hbs: list[HB], source="devtime") -> int:
    if not hbs:
        return 0
    rows = [dict(user_id=user_id, source=source, **h.model_dump()) for h in hbs]
    stmt = insert(models.Heartbeat).values(rows).on_conflict_do_nothing(constraint="uq_hb_dedup")
    res = db.execute(stmt)
    db.commit()
    return res.rowcount
