from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class DrawIn(BaseModel):
    draw_id: str = Field(min_length=1, max_length=10, examples=["01234"])
    draw_date: date
    numbers: list[int] = Field(min_length=1, max_length=10, examples=[[5, 12, 19, 27, 33, 41]])
    special_num: int | None = Field(default=None, examples=[7])
    jackpot_value: int | None = Field(default=None, ge=0)

    @field_validator("draw_id")
    @classmethod
    def _draw_id_digits(cls, v: str) -> str:
        v = v.strip().lstrip("#")
        if not v.isdigit():
            raise ValueError("Mã kỳ quay chỉ gồm chữ số")
        return v.zfill(5)


class DrawOut(BaseModel):
    id: int
    draw_id: str
    draw_date: date
    numbers: list[int]
    special_num: int | None = None
    jackpot_value: int | None = None


class PageOut(BaseModel):
    items: list[DrawOut]
    total: int
    page: int
    page_size: int
    pages: int


ConflictPolicy = Literal["skip", "update"]


class TextImportIn(BaseModel):
    text: str = Field(min_length=1, max_length=2_000_000)
    on_conflict: ConflictPolicy = "skip"


class ImportErrorItem(BaseModel):
    line: int
    raw: str
    error: str


class ImportReport(BaseModel):
    total_lines: int
    inserted: int
    updated: int
    skipped: int
    errors: list[ImportErrorItem]


class PredictIn(BaseModel):
    mode: Literal["weighted", "balanced", "ml"] = "weighted"
    count: int = Field(default=5, ge=1, le=20)
    window: int = Field(default=0, ge=0, description="0 = toàn bộ lịch sử")
    seed: int | None = None


class SyncIn(BaseModel):
    backfill_pages: int = Field(default=1, ge=1, le=250)


class ScrapeLogOut(BaseModel):
    id: int
    game_key: str
    trigger: str
    status: str
    backfill_pages: int
    fetched_count: int
    inserted_count: int
    skipped_count: int
    error_message: str | None = None
    started_at: datetime
    finished_at: datetime


class SyncRunOut(BaseModel):
    log: ScrapeLogOut
    message: str


class SchedulerJobOut(BaseModel):
    id: str
    name: str
    next_run_time: datetime | None = None


class SyncStatusOut(BaseModel):
    game: str
    last_synced: datetime | None = None
    last_status: str | None = None
    logs: list[ScrapeLogOut]
    scheduler_jobs: list[SchedulerJobOut] = []
