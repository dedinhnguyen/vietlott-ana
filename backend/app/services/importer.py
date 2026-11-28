"""Parsing of bulk-pasted text and CSV/Excel files into validated DrawRecords.

Accepted line format (separators: space, tab, comma, semicolon, pipe):
    Mega 6/45 :  <draw_id> <date> n1 n2 n3 n4 n5 n6 [jackpot]
    Lotto 5/35:  <draw_id> <date> n1 n2 n3 n4 n5 <special>
Date-first lines (<date> <draw_id> ...) are also accepted.
Dates: YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY, YYYY/MM/DD, DD.MM.YYYY.
Jackpot may contain thousand separators: 12.345.678.000 or 12,345,678,000.
"""
from __future__ import annotations

import io
import re
from datetime import date, datetime

import pandas as pd

from ..games import GameConfig
from .repository import DrawRecord
from .validation import DrawValidationError, validate_draw

_SPLIT = re.compile(r"[\s,;|\t]+")
_TIME = re.compile(r"^\d{1,2}:\d{2}(:\d{2})?$")
_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y", "%d/%m/%y")


def parse_date(token: str) -> date | None:
    token = token.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(token, fmt).date()
        except ValueError:
            continue
    return None


def _is_int(tok: str) -> bool:
    return tok.isdigit()


def parse_line(game: GameConfig, line: str) -> DrawRecord:
    raw_tokens = [t for t in _SPLIT.split(line.strip()) if t and not _TIME.match(t)]
    tokens = [t.lstrip("#") for t in raw_tokens]
    if len(tokens) < 2 + game.main_count:
        raise DrawValidationError(
            f"Thiếu dữ liệu: cần <mã kỳ> <ngày> + {game.main_count} số"
            + (" + số đặc biệt" if game.special_max else "")
        )

    first_date, second_date = parse_date(tokens[0]), parse_date(tokens[1])
    if _is_int(tokens[0]) and second_date:
        draw_id, draw_date = tokens[0], second_date
    elif first_date and _is_int(tokens[1]):
        draw_id, draw_date = tokens[1], first_date
    else:
        raise DrawValidationError(f"Không nhận diện được mã kỳ/ngày quay từ '{tokens[0]} {tokens[1]}'")

    rest = tokens[2:]
    main_tokens = rest[: game.main_count]
    if not all(_is_int(t) for t in main_tokens):
        raise DrawValidationError(f"Số chính không hợp lệ: {' '.join(main_tokens)}")
    numbers = [int(t) for t in main_tokens]
    tail = rest[game.main_count :]

    special = jackpot = None
    if game.special_max:
        if not tail:
            raise DrawValidationError("Thiếu số đặc biệt")
        if not _is_int(tail[0]):
            raise DrawValidationError(f"Số đặc biệt không hợp lệ: {tail[0]}")
        special = int(tail[0])
        if len(tail) > 1:
            raise DrawValidationError(f"Thừa dữ liệu: {' '.join(tail[1:])}")
    elif tail:
        digits = re.sub(r"[.\s_,]", "", "".join(tail))
        if not digits.isdigit():
            raise DrawValidationError(f"Giá trị Jackpot không hợp lệ: {' '.join(tail)}")
        jackpot = int(digits)

    nums, special, jackpot = validate_draw(game, numbers, special, jackpot)
    return DrawRecord(draw_id=draw_id.zfill(5), draw_date=draw_date, numbers=nums, special_num=special, jackpot_value=jackpot)


def _looks_like_header(line: str) -> bool:
    first = _SPLIT.split(line.strip())[0].lstrip("#") if line.strip() else ""
    return bool(first) and not first.isdigit() and parse_date(first) is None


def parse_text(game: GameConfig, text: str) -> tuple[list[DrawRecord], list[dict], int]:
    records: list[DrawRecord] = []
    errors: list[dict] = []
    total = 0
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("//"):
            continue
        if lineno == 1 and _looks_like_header(line):
            continue
        total += 1
        try:
            records.append(parse_line(game, line))
        except DrawValidationError as exc:
            errors.append({"line": lineno, "raw": line.strip()[:200], "error": str(exc)})
    return records, errors, total


def _cell(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, date):
        return v.isoformat()
    s = str(v).strip()
    if s.lower() in ("nan", "nat", "none"):
        return ""
    if re.fullmatch(r"\d+\.0", s):  # numbers read as float by Excel
        s = s[:-2]
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}", s):
        s = s[:10]
    return s


def _frame_to_lines(game: GameConfig, df: pd.DataFrame) -> list[str]:
    df.columns = [str(c).strip().lower() for c in df.columns]
    canonical = ["draw_id", "draw_date", *game.num_columns]
    if all(c in df.columns for c in canonical):
        extra = "special_num" if game.special_max else "jackpot_value"
        use = canonical + ([extra] if extra in df.columns else [])
        return [" ".join(_cell(v) for v in row if _cell(v)) for row in df[use].itertuples(index=False)]
    return []


def parse_file(game: GameConfig, filename: str, content: bytes) -> tuple[list[DrawRecord], list[dict], int]:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        reader = lambda header: pd.read_excel(io.BytesIO(content), header=header, dtype=object)  # noqa: E731
    elif name.endswith((".csv", ".txt")):
        text = content.decode("utf-8-sig", errors="replace")
        if name.endswith(".txt"):
            return parse_text(game, text)
        reader = lambda header: pd.read_csv(io.StringIO(text), header=header, dtype=str, sep=None, engine="python")  # noqa: E731
    else:
        raise DrawValidationError("Chỉ hỗ trợ file .csv, .txt, .xlsx, .xls")

    try:
        lines = _frame_to_lines(game, reader(0))
        if not lines:  # no recognised header -> treat every row as raw tokens
            df = reader(None)
            lines = [" ".join(_cell(v) for v in row if _cell(v)) for row in df.itertuples(index=False)]
    except DrawValidationError:
        raise
    except Exception as exc:  # pragma: no cover - pandas parser errors
        raise DrawValidationError(f"Không đọc được file: {exc}") from exc
    return parse_text(game, "\n".join(lines))
