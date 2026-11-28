"""Game registry: single source of truth for the rules of each lottery type."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from fastapi import HTTPException


@dataclass(frozen=True)
class GameConfig:
    key: str
    name: str
    main_count: int          # how many main numbers per draw
    main_max: int            # main numbers are in [1, main_max]
    special_max: int | None  # special number range [1, special_max] (None = no special)
    has_jackpot: bool

    @property
    def low_max(self) -> int:
        """Upper bound of the 'low' half (Mega: 1-22 low / 23-45 high, Lotto: 1-17 / 18-35)."""
        return self.main_max // 2

    @property
    def num_columns(self) -> list[str]:
        return [f"num_{i}" for i in range(1, self.main_count + 1)]

    def to_dict(self) -> dict:
        return {**asdict(self), "low_max": self.low_max}


GAMES: dict[str, GameConfig] = {
    "mega645": GameConfig("mega645", "Mega 6/45", 6, 45, None, True),
    "lotto535": GameConfig("lotto535", "Lotto 5/35", 5, 35, 12, False),
}


def get_game(game: str) -> GameConfig:
    """FastAPI dependency: resolves the `{game}` path parameter."""
    cfg = GAMES.get(game)
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"Loại hình '{game}' không tồn tại. Hỗ trợ: {', '.join(GAMES)}")
    return cfg
