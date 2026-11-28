from __future__ import annotations

import csv
import io
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..games import GameConfig, get_game
from ..schemas import ConflictPolicy, DrawIn, DrawOut, ImportReport, PageOut, SyncIn, SyncRunOut, SyncStatusOut, TextImportIn
from ..services import repository as repo
from ..services.importer import parse_file, parse_text
from ..services.scheduler import list_jobs
from ..services.scraper import get_sync_status, log_to_dict, sync_game
from ..services.validation import DrawValidationError, validate_draw

router = APIRouter(prefix="/{game}", tags=["results"])

Game = Annotated[GameConfig, Depends(get_game)]
Db = Annotated[Session, Depends(get_db)]
MAX_UPLOAD = 10 * 1024 * 1024


def _record(game: GameConfig, body: DrawIn) -> repo.DrawRecord:
    try:
        nums, special, jackpot = validate_draw(game, body.numbers, body.special_num, body.jackpot_value)
    except DrawValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return repo.DrawRecord(body.draw_id, body.draw_date, nums, special, jackpot)


@router.get("/results", response_model=PageOut)
def list_results(
    game: Game,
    db: Db,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    search: str | None = Query(None, max_length=50, description="Mã kỳ (≥3 chữ số) hoặc các số cần chứa, vd '7 15 22'"),
    date_from: date | None = None,
    date_to: date | None = None,
):
    return repo.list_results(db, game, page, page_size, search, date_from, date_to)


@router.post("/results", response_model=DrawOut, status_code=201)
def create_result(game: Game, db: Db, body: DrawIn):
    try:
        row = repo.create(db, game, _record(game, body))
    except repo.DuplicateDrawError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return repo.to_out(game, row)


@router.put("/results/{result_id}", response_model=DrawOut)
def update_result(game: Game, db: Db, result_id: int, body: DrawIn):
    row = repo.get(db, game, result_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy kỳ quay")
    try:
        row = repo.update(db, game, row, _record(game, body))
    except repo.DuplicateDrawError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return repo.to_out(game, row)


@router.delete("/results/{result_id}", status_code=204)
def delete_result(game: Game, db: Db, result_id: int):
    row = repo.get(db, game, result_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy kỳ quay")
    repo.delete(db, row)
    return Response(status_code=204)


def _report(db: Session, game: GameConfig, records, errors, total, on_conflict) -> dict:
    counts = repo.upsert_many(db, game, records, on_conflict) if records else {"inserted": 0, "updated": 0, "skipped": 0}
    return {"total_lines": total, **counts, "errors": errors[:200]}


@router.post("/import/text", response_model=ImportReport)
def import_text(game: Game, db: Db, body: TextImportIn):
    records, errors, total = parse_text(game, body.text)
    return _report(db, game, records, errors, total, body.on_conflict)


@router.post("/import/file", response_model=ImportReport)
async def import_file(
    game: Game,
    db: Db,
    file: UploadFile = File(...),
    on_conflict: ConflictPolicy = Form("skip"),
):
    content = await file.read()
    if len(content) > MAX_UPLOAD:
        raise HTTPException(status_code=413, detail="File vượt quá 10MB")
    try:
        records, errors, total = parse_file(game, file.filename or "", content)
    except DrawValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _report(db, game, records, errors, total, on_conflict)


@router.get("/export.csv")
def export_csv(game: Game, db: Db):
    df = repo.load_frame(db, game)
    buf = io.StringIO()
    df.to_csv(buf, index=False, quoting=csv.QUOTE_MINIMAL)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{game.key}_results.csv"'},
    )


@router.post("/sync", response_model=SyncRunOut)
def sync_now(game: Game, db: Db, body: SyncIn = SyncIn()):
    log = sync_game(db, game, backfill_pages=body.backfill_pages, trigger="manual")
    if log.status == "success":
        msg = f"Đã đồng bộ {game.name}: +{log.inserted_count} kỳ mới, bỏ qua {log.skipped_count} kỳ trùng."
    else:
        msg = f"Đồng bộ {game.name} thất bại: {log.error_message or 'Lỗi không xác định'}"
    return {"log": log_to_dict(log), "message": msg}


@router.get("/sync/status", response_model=SyncStatusOut)
def sync_status(game: Game, db: Db, limit: int = Query(10, ge=1, le=50)):
    status = get_sync_status(db, game, limit=limit)
    status["scheduler_jobs"] = list_jobs(game.key)
    return status
