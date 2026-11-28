"""Background APScheduler for automated daily Vietlott result syncing."""
from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from ..database import SessionLocal
from ..games import GAMES
from .scraper import sync_game

logger = logging.getLogger(__name__)
TZ = ZoneInfo("Asia/Ho_Chi_Minh")

scheduler = BackgroundScheduler(timezone=TZ)


def _run_scheduled(game_key: str) -> None:
    game = GAMES[game_key]
    logger.info("Scheduled sync started for %s", game_key)
    with SessionLocal() as db:
        sync_game(db, game, backfill_pages=1, trigger="scheduled")


def start_scheduler() -> None:
    if scheduler.running:
        return
    # Mega 6/45: Wed, Fri, Sun at 18:45 and 19:30 (Asia/Ho_Chi_Minh)
    for h, m in ((18, 45), (19, 30)):
        scheduler.add_job(
            _run_scheduled,
            trigger=CronTrigger(day_of_week="wed,fri,sun", hour=h, minute=m, timezone=TZ),
            args=["mega645"],
            id=f"mega645_{h:02d}{m:02d}",
            name=f"Mega 6/45 ({h:02d}:{m:02d} T4/T6/CN)",
            replace_existing=True,
        )
    # Lotto 5/35: Daily at 14:00 and 22:00 (after 13:00 and 21:00 draws)
    for h, m in ((14, 0), (22, 0)):
        scheduler.add_job(
            _run_scheduled,
            trigger=CronTrigger(hour=h, minute=m, timezone=TZ),
            args=["lotto535"],
            id=f"lotto535_{h:02d}{m:02d}",
            name=f"Lotto 5/35 ({h:02d}:{m:02d} hàng ngày)",
            replace_existing=True,
        )
    scheduler.start()
    logger.info("APScheduler started with %d jobs", len(scheduler.get_jobs()))


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)


def list_jobs(game_key: str | None = None) -> list[dict]:
    jobs = []
    for j in scheduler.get_jobs():
        if game_key and not j.id.startswith(f"{game_key}_"):
            continue
        jobs.append(
            {
                "id": j.id,
                "name": j.name,
                "next_run_time": j.next_run_time,
            }
        )
    return jobs
