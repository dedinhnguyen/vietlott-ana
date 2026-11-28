"""Data-access layer (SQLAlchemy 2.0 style)."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date

import pandas as pd
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..games import GameConfig
from ..models import model_for


@dataclass
class DrawRecord:
    """A validated, normalized draw ready to be persisted."""
    draw_id: str
    draw_date: date
    numbers: list[int]
    special_num: int | None = None
    jackpot_value: int | None = None


class DuplicateDrawError(Exception):
    pass


def to_out(game: GameConfig, row) -> dict:
    return {
        "id": row.id,
        "draw_id": row.draw_id,
        "draw_date": row.draw_date,
        "numbers": [getattr(row, c) for c in game.num_columns],
        "special_num": getattr(row, "special_num", None),
        "jackpot_value": getattr(row, "jackpot_value", None),
    }


def _apply(game: GameConfig, row, rec: DrawRecord) -> None:
    row.draw_id = rec.draw_id
    row.draw_date = rec.draw_date
    for col, n in zip(game.num_columns, rec.numbers):
        setattr(row, col, n)
    if game.special_max:
        row.special_num = rec.special_num
    if game.has_jackpot:
        row.jackpot_value = rec.jackpot_value


def list_results(
    db: Session,
    game: GameConfig,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    M = model_for(game.key)
    cols = [getattr(M, c) for c in game.num_columns]
    stmt = select(M)
    if date_from:
        stmt = stmt.where(M.draw_date >= date_from)
    if date_to:
        stmt = stmt.where(M.draw_date <= date_to)

    if search and search.strip():
        s = search.strip().lstrip("#")
        nums = [int(x) for x in re.findall(r"\d+", s)]
        if re.fullmatch(r"[\d\s,;.\-]+", s) and nums:
            if len(nums) == 1 and len(re.findall(r"\d+", s)[0]) >= 3:
                # 3+ digits => draw id
                stmt = stmt.where(M.draw_id.like(f"%{nums[0]}%"))
            else:
                # one or many 1-2 digit numbers => draws containing ALL of them
                for n in nums:
                    stmt = stmt.where(or_(*[c == n for c in cols]))
        else:
            stmt = stmt.where(M.draw_id.like(f"%{s}%"))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(M.draw_date.desc(), M.draw_id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [to_out(game, r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, math.ceil(total / page_size)),
    }


def get(db: Session, game: GameConfig, result_id: int):
    return db.get(model_for(game.key), result_id)


def create(db: Session, game: GameConfig, rec: DrawRecord):
    M = model_for(game.key)
    if db.scalar(select(M.id).where(M.draw_id == rec.draw_id)):
        raise DuplicateDrawError(f"Kỳ quay #{rec.draw_id} đã tồn tại")
    row = M()
    _apply(game, row, rec)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def update(db: Session, game: GameConfig, row, rec: DrawRecord):
    M = model_for(game.key)
    clash = db.scalar(select(M.id).where(M.draw_id == rec.draw_id, M.id != row.id))
    if clash:
        raise DuplicateDrawError(f"Kỳ quay #{rec.draw_id} đã tồn tại")
    _apply(game, row, rec)
    db.commit()
    db.refresh(row)
    return row


def delete(db: Session, row) -> None:
    db.delete(row)
    db.commit()


def upsert_many(db: Session, game: GameConfig, records: list[DrawRecord], on_conflict: str = "skip") -> dict:
    """Bulk insert. Duplicates (in DB or within the batch) are skipped or updated."""
    M = model_for(game.key)
    inserted = updated = skipped = 0
    seen: set[str] = set()
    ids = [r.draw_id for r in records]
    existing: dict[str, object] = {}
    for i in range(0, len(ids), 500):
        chunk = ids[i : i + 500]
        for row in db.scalars(select(M).where(M.draw_id.in_(chunk))):
            existing[row.draw_id] = row

    for rec in records:
        if rec.draw_id in seen:
            skipped += 1
            continue
        seen.add(rec.draw_id)
        row = existing.get(rec.draw_id)
        if row is not None:
            if on_conflict == "update":
                _apply(game, row, rec)
                updated += 1
            else:
                skipped += 1
            continue
        new = M()
        _apply(game, new, rec)
        db.add(new)
        inserted += 1
    db.commit()
    return {"inserted": inserted, "updated": updated, "skipped": skipped}


def load_frame(db: Session, game: GameConfig) -> pd.DataFrame:
    """Full history, chronologically ascending, as a DataFrame for analytics/ML."""
    M = model_for(game.key)
    cols = ["draw_id", "draw_date", *game.num_columns]
    if game.special_max:
        cols.append("special_num")
    if game.has_jackpot:
        cols.append("jackpot_value")
    rows = db.execute(select(*[getattr(M, c) for c in cols]).order_by(M.draw_date, M.draw_id)).all()
    return pd.DataFrame(rows, columns=cols)


def count(db: Session, game: GameConfig) -> int:
    M = model_for(game.key)
    return db.scalar(select(func.count(M.id))) or 0
