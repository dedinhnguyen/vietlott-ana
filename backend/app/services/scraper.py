"""Automated Vietlott web scraper & backfill service.

Scrapes official SSR result tables from vietlott.vn (and supports AjaxPro pagination
for multi-page historical backfill). Normalizes dates (YYYY-MM-DD), draw IDs (00xxx),
sorted integers, and separates Lotto 5/35's special_num. Persists idempotently via
upsert_many(..., on_conflict="skip") and records every run in `scrape_logs`.

Standalone CLI usage (for Cronjob / GitHub Actions):
    python -m app.services.scraper --game all --backfill-pages 1
    python -m app.services.scraper --game mega645 --backfill-pages 10
"""
from __future__ import annotations

import argparse
import json
import logging
import re
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..database import Base, SessionLocal, engine
from ..games import GAMES, GameConfig
from ..models import ScrapeLog
from . import repository as repo
from .importer import parse_date
from .validation import DrawValidationError, validate_draw

logger = logging.getLogger(__name__)

SOURCE_URLS: dict[str, str] = {
    "mega645": "https://vietlott.vn/vi/trung-thuong/ket-qua-trung-thuong/winning-number-645",
    "lotto535": "https://vietlott.vn/vi/trung-thuong/ket-qua-trung-thuong/winning-number-535",
}

AJAXPRO_PARTS: dict[str, tuple[str, str]] = {
    "mega645": (
        "https://vietlott.vn/ajaxpro/Vietlott.PlugIn.WebParts.Game645CompareWebPart,Vietlott.PlugIn.WebParts.ashx",
        "7c6afa73",
    ),
    "lotto535": (
        "https://vietlott.vn/ajaxpro/Vietlott.PlugIn.WebParts.Game535CompareWebPart,Vietlott.PlugIn.WebParts.ashx",
        "7c6afa73",
    ),
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
}


class ScrapeError(RuntimeError):
    pass


def parse_vietlott_html(game: GameConfig, html: str) -> list[repo.DrawRecord]:
    """Extract and normalize DrawRecords from a Vietlott result table HTML fragment/page."""
    soup = BeautifulSoup(html, "html.parser")
    rows = soup.select("table tr")
    if not rows:
        raise ScrapeError(f"Không tìm thấy bảng kết quả HTML cho {game.name}")

    records: list[repo.DrawRecord] = []
    for tr in rows:
        tds = tr.find_all("td")
        if len(tds) < 3:
            continue

        date_text = tds[0].get_text(" ", strip=True)
        draw_date = parse_date(date_text.split()[0]) if date_text else None
        raw_id = re.sub(r"\D", "", tds[1].get_text(strip=True))
        if not draw_date or not raw_id:
            continue

        balls = [b.get_text(strip=True) for b in tds[2].select(".bong_tron")]
        if not balls:
            balls = re.findall(r"\d+", tds[2].get_text(" ", strip=True))

        expected_balls = game.main_count + (1 if game.special_max else 0)
        if len(balls) < expected_balls:
            continue

        try:
            nums_raw = [int(x) for x in balls[: game.main_count]]
            special_raw = int(balls[game.main_count]) if game.special_max else None
            nums, special, _ = validate_draw(game, nums_raw, special_raw, None)
        except (ValueError, DrawValidationError) as exc:
            logger.warning("Bỏ qua dòng không hợp lệ (%s %s): %s", raw_id, date_text, exc)
            continue

        records.append(
            repo.DrawRecord(
                draw_id=raw_id.zfill(5),
                draw_date=draw_date,
                numbers=nums,
                special_num=special,
                jackpot_value=None,
            )
        )

    if not records:
        raise ScrapeError(f"Cấu trúc HTML thay đổi hoặc không trích xuất được kỳ quay nào cho {game.name}")
    return records


def _get_render_info(session: requests.Session, game: GameConfig, timeout: int = 15) -> dict:
    r_info = session.post(
        "https://vietlott.vn/ajaxpro/Vietlott.Utility.WebEnvironments,Vietlott.Utility.ashx",
        data=json.dumps({"SiteId": "main.frontend.vi"}),
        headers={
            **HEADERS,
            "Content-Type": "application/json; charset=utf-8",
            "X-AjaxPro-Method": "ServerSideFrontEndCreateRenderInfo",
            "Referer": SOURCE_URLS[game.key],
        },
        timeout=timeout,
    )
    r_info.raise_for_status()
    info = json.loads(r_info.text.strip().rstrip(";/*")).get("value")
    if not isinstance(info, dict):
        raise ScrapeError("Không lấy được ORenderInfo từ Vietlott")
    info["SiteLang"] = "vi"
    return info


def _fetch_ajax_page(
    session: requests.Session,
    game: GameConfig,
    page_index: int,
    render_info: dict,
    timeout: int = 15,
) -> str | None:
    """Fetch subsequent result pages (page_index >= 1) via Vietlott's AjaxPro endpoint."""
    if game.key not in AJAXPRO_PARTS:
        return None
    ajax_url, token = AJAXPRO_PARTS[game.key]
    payload = {
        "ORenderInfo": render_info,
        "Key": token,
        "GameDrawId": "",
        "ArrayNumbers": [[""] * 18] * 6,
        "CheckMulti": False,
        "PageIndex": page_index,
    }
    resp = session.post(
        ajax_url,
        data=json.dumps(payload),
        headers={
            **HEADERS,
            "Content-Type": "application/json; charset=utf-8",
            "X-AjaxPro-Method": "ServerSideDrawResult",
            "Referer": SOURCE_URLS[game.key],
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    text = resp.text.strip().rstrip(";/*")
    data = json.loads(text)
    val = data.get("value") if isinstance(data, dict) else None
    if isinstance(val, dict) and not val.get("Error") and val.get("HtmlContent"):
        return str(val["HtmlContent"])
    return None


def fetch_draws(game: GameConfig, backfill_pages: int = 1, timeout: int = 15) -> list[repo.DrawRecord]:
    """Fetch 1 or more pages of draw results for `game`."""
    url = SOURCE_URLS.get(game.key)
    if not url:
        raise ScrapeError(f"Chưa cấu hình nguồn cào cho {game.key}")

    with requests.Session() as session:
        session.headers.update(HEADERS)
        resp = session.get(url, timeout=timeout)
        resp.raise_for_status()
        all_records = parse_vietlott_html(game, resp.text)

        if backfill_pages > 1:
            render_info = _get_render_info(session, game, timeout=timeout)
            for page_idx in range(1, backfill_pages):
                try:
                    html_frag = _fetch_ajax_page(session, game, page_idx, render_info, timeout=timeout)
                    if not html_frag:
                        break
                    all_records.extend(parse_vietlott_html(game, html_frag))
                except Exception as exc:  # pragma: no cover - network/remote pagination fallback
                    logger.warning("Không lấy được trang backfill %d cho %s: %s", page_idx, game.key, exc)
                    break

    # Deduplicate within fetched batch preserving order
    seen: set[str] = set()
    unique: list[repo.DrawRecord] = []
    for rec in all_records:
        if rec.draw_id not in seen:
            seen.add(rec.draw_id)
            unique.append(rec)
    return unique


def sync_game(
    db: Session,
    game: GameConfig,
    backfill_pages: int = 1,
    trigger: str = "manual",
) -> ScrapeLog:
    """Run scraper for `game`, upsert idempotently, and persist a ScrapeLog row."""
    started = datetime.now(timezone.utc).replace(tzinfo=None)
    fetched = inserted = skipped = 0
    status = "success"
    err_msg: str | None = None

    try:
        records = fetch_draws(game, backfill_pages=backfill_pages)
        fetched = len(records)
        res = repo.upsert_many(db, game, records, on_conflict="skip")
        inserted = res["inserted"]
        skipped = res["skipped"]
    except Exception as exc:
        status = "error"
        err_msg = str(exc)[:1000]
        logger.exception("Lỗi đồng bộ %s (%s): %s", game.key, trigger, exc)

    finished = datetime.now(timezone.utc).replace(tzinfo=None)
    log = ScrapeLog(
        game_key=game.key,
        trigger=trigger,
        status=status,
        backfill_pages=backfill_pages,
        fetched_count=fetched,
        inserted_count=inserted,
        skipped_count=skipped,
        error_message=err_msg,
        started_at=started,
        finished_at=finished,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def log_to_dict(log: ScrapeLog) -> dict:
    return {
        "id": log.id,
        "game_key": log.game_key,
        "trigger": log.trigger,
        "status": log.status,
        "backfill_pages": log.backfill_pages,
        "fetched_count": log.fetched_count,
        "inserted_count": log.inserted_count,
        "skipped_count": log.skipped_count,
        "error_message": log.error_message,
        "started_at": log.started_at,
        "finished_at": log.finished_at,
    }


def get_sync_status(db: Session, game: GameConfig, limit: int = 10) -> dict:
    logs = db.scalars(
        select(ScrapeLog).where(ScrapeLog.game_key == game.key).order_by(desc(ScrapeLog.id)).limit(limit)
    ).all()
    last_ok = db.scalar(
        select(ScrapeLog)
        .where(ScrapeLog.game_key == game.key, ScrapeLog.status == "success")
        .order_by(desc(ScrapeLog.id))
        .limit(1)
    )
    return {
        "game": game.key,
        "last_synced": last_ok.finished_at if last_ok else None,
        "last_status": logs[0].status if logs else None,
        "logs": [log_to_dict(l) for l in logs],
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    ap = argparse.ArgumentParser(description="Vietlott Automated Scraper CLI")
    ap.add_argument("--game", choices=["all", *GAMES.keys()], default="all")
    ap.add_argument("--backfill-pages", type=int, default=1, help="Số trang lịch sử cần cào (mặc định 1)")
    args = ap.parse_args()

    Base.metadata.create_all(bind=engine)
    targets = list(GAMES.values()) if args.game == "all" else [GAMES[args.game]]
    with SessionLocal() as db:
        for g in targets:
            log = sync_game(db, g, backfill_pages=args.backfill_pages, trigger="cli")
            print(
                f"[{g.key}] status={log.status} fetched={log.fetched_count} "
                f"inserted={log.inserted_count} skipped={log.skipped_count} err={log.error_message}"
            )


if __name__ == "__main__":
    main()
