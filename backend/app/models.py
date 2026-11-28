"""ORM models. Each game has its own physically separate table.

Integrity is enforced at the DB level too:
  * strictly ascending numbers  (num_1 < num_2 < ...)  => sorted AND no duplicates
  * num_1 >= 1 and num_last <= max                     => range check
  * special_num in [1, 12] for Lotto 5/35
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, Index, Integer, SmallInteger, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Mega645Result(Base):
    __tablename__ = "mega_645_results"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    draw_id: Mapped[str] = mapped_column(String(10), unique=True, index=True, nullable=False)
    draw_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    num_1: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    num_2: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    num_3: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    num_4: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    num_5: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    num_6: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    jackpot_value: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    __table_args__ = (
        CheckConstraint("num_1 >= 1 AND num_6 <= 45", name="ck_mega_range"),
        CheckConstraint(
            "num_1 < num_2 AND num_2 < num_3 AND num_3 < num_4 AND num_4 < num_5 AND num_5 < num_6",
            name="ck_mega_sorted_unique",
        ),
        CheckConstraint("jackpot_value IS NULL OR jackpot_value >= 0", name="ck_mega_jackpot"),
        Index("ix_mega_date_draw", "draw_date", "draw_id"),
    )


class Lotto535Result(Base):
    __tablename__ = "lotto_535_results"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    draw_id: Mapped[str] = mapped_column(String(10), unique=True, index=True, nullable=False)
    draw_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    num_1: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    num_2: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    num_3: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    num_4: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    num_5: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    special_num: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    __table_args__ = (
        CheckConstraint("num_1 >= 1 AND num_5 <= 35", name="ck_lotto_range"),
        CheckConstraint(
            "num_1 < num_2 AND num_2 < num_3 AND num_3 < num_4 AND num_4 < num_5",
            name="ck_lotto_sorted_unique",
        ),
        CheckConstraint("special_num BETWEEN 1 AND 12", name="ck_lotto_special"),
        Index("ix_lotto_date_draw", "draw_date", "draw_id"),
    )


MODELS: dict[str, type[Mega645Result] | type[Lotto535Result]] = {
    "mega645": Mega645Result,
    "lotto535": Lotto535Result,
}


class ScrapeLog(Base):
    __tablename__ = "scrape_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    game_key: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    trigger: Mapped[str] = mapped_column(String(20), nullable=False)  # manual | scheduled | cli
    status: Mapped[str] = mapped_column(String(20), nullable=False)   # success | error
    backfill_pages: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    fetched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    inserted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


def model_for(game_key: str):
    return MODELS[game_key]
