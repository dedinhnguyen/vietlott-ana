"""Domain validation shared by manual entry, bulk paste and file import."""
from __future__ import annotations

from collections import Counter

from ..games import GameConfig


class DrawValidationError(ValueError):
    pass


def validate_draw(
    game: GameConfig,
    numbers: list[int],
    special_num: int | None,
    jackpot_value: int | None = None,
) -> tuple[list[int], int | None, int | None]:
    """Return (sorted numbers, special, jackpot) or raise DrawValidationError (Vietnamese message)."""
    k, mx = game.main_count, game.main_max
    if len(numbers) != k:
        raise DrawValidationError(f"Cần đúng {k} số chính, nhận được {len(numbers)} số")

    out_of_range = [n for n in numbers if not 1 <= n <= mx]
    if out_of_range:
        raise DrawValidationError(
            f"Số chính phải trong khoảng 01-{mx:02d}: {', '.join(str(n) for n in out_of_range)}"
        )

    dups = sorted(n for n, c in Counter(numbers).items() if c > 1)
    if dups:
        raise DrawValidationError(f"Trùng số trong cùng bộ số: {', '.join(f'{n:02d}' for n in dups)}")

    if game.special_max:
        if special_num is None:
            raise DrawValidationError(f"Thiếu số đặc biệt (01-{game.special_max:02d})")
        if not 1 <= special_num <= game.special_max:
            raise DrawValidationError(f"Số đặc biệt phải trong khoảng 01-{game.special_max:02d}: {special_num}")
    elif special_num is not None:
        raise DrawValidationError(f"{game.name} không có số đặc biệt")

    if jackpot_value is not None:
        if jackpot_value < 0:
            raise DrawValidationError("Giá trị Jackpot không được âm")
        if not game.has_jackpot:
            jackpot_value = None

    return sorted(numbers), special_num, jackpot_value
