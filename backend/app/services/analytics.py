"""Statistical analytics (pandas / numpy).

All heavy lifting is vectorised over a one-hot matrix `oh` of shape (T draws, N numbers)
where oh[t, n-1] == 1 iff number n appeared in draw t (chronological order).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..games import GameConfig

Z_70 = 1.0364  # two-sided 70% central interval of N(0,1)


# --------------------------------------------------------------------------- primitives
def frame_to_arrays(game: GameConfig, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray | None]:
    if df.empty:
        return np.zeros((0, game.main_count), dtype=int), (np.zeros(0, dtype=int) if game.special_max else None)
    draws = df[game.num_columns].to_numpy(dtype=int)
    specials = df["special_num"].to_numpy(dtype=int) if game.special_max else None
    return draws, specials


def onehot(draws: np.ndarray, n_max: int) -> np.ndarray:
    if draws.ndim == 1:
        draws = draws.reshape(-1, 1)
    T, k = draws.shape
    oh = np.zeros((T, n_max), dtype=np.int8)
    if T:
        oh[np.repeat(np.arange(T), k), draws.ravel() - 1] = 1
    return oh


def resolve_window(T: int, window: int | None) -> int:
    return T if not window or window <= 0 or window > T else int(window)


def theoretical_sum(game: GameConfig) -> tuple[float, float]:
    """Mean / std of the sum of k numbers drawn without replacement from 1..N."""
    k, n = game.main_count, game.main_max
    mean = k * (n + 1) / 2
    var = k * (n + 1) * (n - k) / 12
    return mean, math.sqrt(var)


def sum_zone(game: GameConfig, sums: np.ndarray) -> tuple[int, int]:
    """Central 70% band of the sum distribution (empirical P15-P85, theoretical fallback)."""
    if sums.size >= 20:
        lo, hi = np.percentile(sums, [15, 85])
    else:
        mu, sd = theoretical_sum(game)
        lo, hi = mu - Z_70 * sd, mu + Z_70 * sd
    return int(math.floor(lo)), int(math.ceil(hi))


def max_run(nums) -> int:
    nums = sorted(nums)
    best = cur = 1
    for a, b in zip(nums, nums[1:]):
        cur = cur + 1 if b == a + 1 else 1
        best = max(best, cur)
    return best


@dataclass
class GapArrays:
    current: np.ndarray  # draws since last appearance
    average: np.ndarray  # shrunk mean of historical gaps
    maximum: np.ndarray
    last_idx: np.ndarray  # -1 if never seen
    appearances: np.ndarray

    @property
    def ratio(self) -> np.ndarray:
        return (self.current + 1) / (self.average + 1)


def gap_arrays(oh: np.ndarray, picks_per_draw: int) -> GapArrays:
    T, N = oh.shape
    prior = N / picks_per_draw - 1  # expected gap for a fair draw
    cur = np.full(N, float(T))
    avg = np.full(N, prior)
    mx = np.full(N, float(T))
    last = np.full(N, -1)
    cnt = oh.sum(axis=0).astype(int)
    for j in range(N):
        idx = np.flatnonzero(oh[:, j])
        if idx.size == 0:
            continue
        last[j] = idx[-1]
        cur[j] = T - 1 - idx[-1]
        gaps = np.diff(idx) - 1
        # Bayesian shrinkage toward the theoretical gap (stabilises small samples)
        avg[j] = (gaps.sum() + 2 * prior) / (gaps.size + 2)
        mx[j] = max(gaps.max() if gaps.size else 0, cur[j], idx[0])
    return GapArrays(cur, avg, mx, last, cnt)


def gap_status(ratio: float) -> str:
    if ratio < 0.75:
        return "fresh"      # vừa xuất hiện
    if ratio <= 1.5:
        return "due"        # đang ở chu kỳ rơi (≈ chu kỳ gan trung bình)
    return "overdue"        # gan


def _r(x: float, nd: int = 2) -> float:
    return float(round(float(x), nd))


# --------------------------------------------------------------------------- sections
def frequency_section(oh_w: np.ndarray, picks: int, hot_share: float = 0.2) -> dict:
    W, N = oh_w.shape
    counts = oh_w.sum(axis=0).astype(int)
    p = picks / N
    expected = W * p
    sd = math.sqrt(W * p * (1 - p)) or 1.0
    z = (counts - expected) / sd

    # recency as tie-breaker: more recent last appearance ranks hotter
    last_seen = np.array([np.flatnonzero(oh_w[:, j])[-1] if counts[j] else -1 for j in range(N)])
    order_hot = sorted(range(N), key=lambda j: (-counts[j], -last_seen[j]))
    order_cold = sorted(range(N), key=lambda j: (counts[j], last_seen[j]))
    n_group = max(picks, round(N * hot_share))
    hot = [j + 1 for j in order_hot[:n_group]]
    cold = [j + 1 for j in order_cold[:n_group]]
    hot_set, cold_set = set(hot), set(cold)

    items = [
        {
            "number": j + 1,
            "count": int(counts[j]),
            "pct": _r(100 * counts[j] / W if W else 0, 1),
            "z": _r(z[j]),
            "status": "hot" if j + 1 in hot_set else "cold" if j + 1 in cold_set else "neutral",
        }
        for j in range(N)
    ]
    return {"expected": _r(expected), "items": items, "hot": hot, "cold": cold}


def gap_section(oh: np.ndarray, picks: int, draw_ids: list[str], draw_dates: list) -> dict:
    T, N = oh.shape
    g = gap_arrays(oh, picks)
    ratio = g.ratio
    items = []
    for j in range(N):
        li = int(g.last_idx[j])
        items.append({
            "number": j + 1,
            "current_gap": int(g.current[j]),
            "avg_gap": _r(g.average[j], 1),
            "max_gap": int(g.maximum[j]),
            "ratio": _r(ratio[j]),
            "status": gap_status(ratio[j]),
            "appearances": int(g.appearances[j]),
            "last_draw_id": draw_ids[li] if li >= 0 else None,
            "last_date": draw_dates[li] if li >= 0 else None,
        })
    return {"expected_gap": _r(N / picks - 1, 1), "items": items}


def _distribution(values: np.ndarray, k: int, label) -> list[dict]:
    W = values.size
    return [
        {"key": i, "label": label(i), "count": int((values == i).sum()), "pct": _r(100 * (values == i).sum() / W if W else 0, 1)}
        for i in range(k + 1)
    ]


def structure_section(game: GameConfig, draws_w: np.ndarray) -> dict:
    W, k = draws_w.shape
    evens = (draws_w % 2 == 0).sum(axis=1) if W else np.zeros(0, int)
    highs = (draws_w > game.low_max).sum(axis=1) if W else np.zeros(0, int)
    sums = draws_w.sum(axis=1) if W else np.zeros(0, int)
    mu, sd = theoretical_sum(game)
    lo, hi = sum_zone(game, sums)

    # histogram with theoretical normal overlay (expected draws per bin)
    step = 10
    lo_edge = int(math.floor(min(sums.min() if W else mu, mu - 3 * sd) / step) * step)
    hi_edge = int(math.ceil(max(sums.max() if W else mu, mu + 3 * sd) / step) * step)
    lo_edge = max(lo_edge, k * (k + 1) // 2 // step * step)
    cdf = lambda x: 0.5 * (1 + math.erf((x - mu) / (sd * math.sqrt(2))))  # noqa: E731
    hist = []
    for a in range(lo_edge, hi_edge, step):
        b = a + step - 1
        cnt = int(((sums >= a) & (sums <= b)).sum())
        hist.append({
            "bin": f"{a}-{b}", "start": a, "end": b, "count": cnt,
            "expected": _r(W * (cdf(b + 0.5) - cdf(a - 0.5))),
            "in_zone": bool(b >= lo and a <= hi),
        })

    runs = np.array([max_run(r) for r in draws_w]) if W else np.zeros(0, int)
    return {
        "low_max": game.low_max,
        "even_odd": _distribution(evens, k, lambda e: f"{e} Chẵn - {k - e} Lẻ"),
        "high_low": _distribution(highs, k, lambda h: f"{h} Cao - {k - h} Thấp"),
        "sum": {
            "mean": _r(sums.mean() if W else 0), "std": _r(sums.std(ddof=1) if W > 1 else 0),
            "median": _r(np.median(sums) if W else 0),
            "min": int(sums.min()) if W else 0, "max": int(sums.max()) if W else 0,
            "zone_low": lo, "zone_high": hi,
            "theoretical_mean": _r(mu), "theoretical_std": _r(sd),
            "histogram": hist,
            "series": [int(s) for s in sums[-60:]],
        },
        "consecutive": {
            "with_pair_pct": _r(100 * (runs >= 2).mean() if W else 0, 1),
            "distribution": [
                {"run": r, "label": "Không liên tiếp" if r == 1 else f"{r} số liên tiếp", "count": int((runs == r).sum())}
                for r in range(1, k + 1)
            ],
        },
    }


def pair_section(oh_w: np.ndarray, picks: int, top_n: int = 15) -> dict:
    W, N = oh_w.shape
    co = oh_w.T.astype(np.int32) @ oh_w.astype(np.int32)
    np.fill_diagonal(co, 0)
    iu = np.triu_indices(N, k=1)
    vals = co[iu]
    order = np.argsort(-vals, kind="stable")[:top_n]
    expected = W * picks * (picks - 1) / (N * (N - 1))
    return {
        "matrix": co.tolist(),
        "max": int(vals.max()) if vals.size else 0,
        "expected": _r(expected),
        "top": [{"a": int(iu[0][i] + 1), "b": int(iu[1][i] + 1), "count": int(vals[i])} for i in order if vals[i] > 0],
    }


# --------------------------------------------------------------------------- entry point
def compute_analytics(game: GameConfig, df: pd.DataFrame, window: int | None = 0) -> dict:
    draws, specials = frame_to_arrays(game, df)
    T = draws.shape[0]
    W = resolve_window(T, window)
    draw_ids = df["draw_id"].tolist() if T else []
    draw_dates = df["draw_date"].tolist() if T else []
    oh = onehot(draws, game.main_max)
    oh_w, draws_w = oh[T - W :], draws[T - W :]

    latest = None
    if T:
        row = df.iloc[-1]
        latest = {
            "draw_id": row["draw_id"], "draw_date": row["draw_date"],
            "numbers": draws[-1].tolist(),
            "special_num": int(specials[-1]) if specials is not None else None,
            "jackpot_value": (None if not game.has_jackpot or pd.isna(row.get("jackpot_value")) else int(row["jackpot_value"])),
        }

    special = None
    if specials is not None and T:
        s_oh = onehot(specials.reshape(-1, 1), game.special_max)
        special = {
            "frequency": frequency_section(s_oh[T - W :], 1, hot_share=0.25),
            "gaps": gap_section(s_oh, 1, draw_ids, draw_dates),
        }

    return {
        "game": game.to_dict(),
        "window": W,
        "total_draws": T,
        "date_range": {"from": draw_dates[T - W] if T else None, "to": draw_dates[-1] if T else None},
        "latest": latest,
        "frequency": frequency_section(oh_w, game.main_count) if T else None,
        "gaps": gap_section(oh, game.main_count, draw_ids, draw_dates) if T else None,
        "structure": structure_section(game, draws_w) if T else None,
        "pairs": pair_section(oh_w, game.main_count) if T else None,
        "special": special,
    }
