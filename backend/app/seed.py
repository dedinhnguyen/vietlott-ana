"""Seed loader.

Seed CSVs live in backend/seed_data/ and are imported through the same parser/validator
used by the bulk-import feature.

    python -m app.seed            # seed empty tables only
    python -m app.seed --reset    # drop all rows and re-seed
    python -m app.seed --regenerate  # rebuild the CSV files (deterministic simulation)
"""
from __future__ import annotations

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from .database import Base, SessionLocal, engine
from .games import GAMES
from .models import model_for
from .services import repository as repo
from .services.importer import parse_file

SEED_DIR = Path(__file__).resolve().parent.parent / "seed_data"
SEED_FILES = {"mega645": "mega_645_seed.csv", "lotto535": "lotto_535_seed.csv"}


def seed_if_empty(db: Session, force: bool = False) -> dict[str, int]:
    out = {}
    for key, fname in SEED_FILES.items():
        game = GAMES[key]
        if not force and repo.count(db, game) > 0:
            out[key] = 0
            continue
        path = SEED_DIR / fname
        if not path.exists():
            generate_seed_files()
        records, errors, _ = parse_file(game, fname, path.read_bytes())
        if errors:
            raise RuntimeError(f"Seed file {fname} invalid: {errors[:3]}")
        out[key] = repo.upsert_many(db, game, records, "skip")["inserted"]
    return out


# --------------------------------------------------------------------------- generator
def generate_seed_files(n_draws: int = 50, end: date = date(2026, 11, 27)) -> None:
    """Deterministic, rule-accurate simulation (uniform random draws, real schedules)."""
    SEED_DIR.mkdir(parents=True, exist_ok=True)

    # Mega 6/45: draws on Wed / Fri / Sun
    rng = random.Random(645)
    dates, d = [], end
    while len(dates) < n_draws:
        if d.weekday() in (2, 4, 6):
            dates.append(d)
        d -= timedelta(days=1)
    dates.reverse()
    jackpot = 12_000_000_000
    lines = ["draw_id,draw_date,num_1,num_2,num_3,num_4,num_5,num_6,jackpot_value"]
    first_id = 1615 - n_draws + 1
    for i, dt in enumerate(dates):
        nums = sorted(rng.sample(range(1, 46), 6))
        jackpot += rng.randint(8, 20) * 100_000_000 + rng.randint(0, 99) * 1_000_000
        lines.append(f"{first_id + i:05d},{dt.isoformat()},{','.join(map(str, nums))},{jackpot}")
        if rng.random() < 0.05:  # jackpot hit -> reset
            jackpot = 12_000_000_000
    (SEED_DIR / SEED_FILES["mega645"]).write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Lotto 5/35: two draws per day (13:00 & 21:00), special number 1-12
    rng = random.Random(535)
    lines = ["draw_id,draw_date,num_1,num_2,num_3,num_4,num_5,special_num"]
    first_id = 1030 - n_draws + 1
    days = (n_draws + 1) // 2
    for i in range(n_draws):
        dt = end - timedelta(days=days - 1 - i // 2)
        nums = sorted(rng.sample(range(1, 36), 5))
        lines.append(f"{first_id + i:05d},{dt.isoformat()},{','.join(map(str, nums))},{rng.randint(1, 12)}")
    (SEED_DIR / SEED_FILES["lotto535"]).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="Delete all rows then seed")
    ap.add_argument("--regenerate", action="store_true", help="Rebuild seed CSV files")
    args = ap.parse_args()
    if args.regenerate:
        generate_seed_files()
        print(f"Seed CSVs written to {SEED_DIR}")
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if args.reset:
            for key in GAMES:
                db.execute(delete(model_for(key)))
            db.commit()
        print("Seeded:", seed_if_empty(db, force=args.reset))


if __name__ == "__main__":
    main()
