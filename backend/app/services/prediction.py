"""Prediction engine – 3 interchangeable strategies.

IMPORTANT: lottery draws are independent, uniformly random events. None of these
strategies can raise the true probability of winning; they only produce tickets that
follow historical *statistical shapes*. The ML mode reports an honest out-of-sample
benchmark (AUC / hit-rate vs. random baseline) so users can see that for themselves.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..games import GameConfig
from .analytics import (
    frame_to_arrays,
    gap_arrays,
    gap_status,
    max_run,
    onehot,
    resolve_window,
    sum_zone,
    theoretical_sum,
)

MODE_LABELS = {
    "weighted": "Weighted Random (Xác suất có trọng số)",
    "balanced": "Balanced Pattern Filter (Lọc theo quy luật phân phối)",
    "ml": "Machine Learning (Random Forest + Markov Chain)",
}
MIN_DRAWS_ML = 25


class PredictionError(ValueError):
    pass


# --------------------------------------------------------------------------- context
@dataclass
class Context:
    game: GameConfig
    draws: np.ndarray
    oh: np.ndarray
    window: int
    freq_window: np.ndarray
    freq_all: np.ndarray
    gap_ratio: np.ndarray
    gap_status: list[str]
    hot: set[int]
    sum_lo: int
    sum_hi: int
    past: set[tuple[int, ...]]
    special_weights: np.ndarray | None = None
    special_status: list[str] = field(default_factory=list)

    @property
    def N(self) -> int:
        return self.game.main_max

    @property
    def k(self) -> int:
        return self.game.main_count


def _minmax(x: np.ndarray) -> np.ndarray:
    rng = x.max() - x.min()
    return (x - x.min()) / rng if rng > 1e-12 else np.full_like(x, 0.5, dtype=float)


def _due_score(ratio: np.ndarray) -> np.ndarray:
    """Peaks when the current gap ≈ the number's average gap (chạm ngưỡng chu kỳ gan TB)."""
    return np.exp(-(((ratio - 1.0) / 0.35) ** 2))


def build_context(game: GameConfig, df: pd.DataFrame, window: int) -> Context:
    draws, specials = frame_to_arrays(game, df)
    T = draws.shape[0]
    if T < 5:
        raise PredictionError("Cần tối thiểu 5 kỳ quay để sinh dự đoán")
    W = resolve_window(T, window)
    oh = onehot(draws, game.main_max)
    fw = oh[T - W :].mean(axis=0)
    fa = oh.mean(axis=0)
    g = gap_arrays(oh, game.main_count)
    ratio = g.ratio
    n_hot = max(game.main_count, round(game.main_max * 0.2))
    counts_w = oh[T - W :].sum(axis=0)
    hot = {int(j + 1) for j in np.argsort(-counts_w, kind="stable")[:n_hot]}
    lo, hi = sum_zone(game, draws[T - W :].sum(axis=1))

    ctx = Context(
        game=game, draws=draws, oh=oh, window=W, freq_window=fw, freq_all=fa,
        gap_ratio=ratio, gap_status=[gap_status(r) for r in ratio], hot=hot,
        sum_lo=lo, sum_hi=hi, past={tuple(r) for r in draws.tolist()},
    )
    if specials is not None:
        s_oh = onehot(specials.reshape(-1, 1), game.special_max)
        sg = gap_arrays(s_oh, 1)
        sf = _minmax(0.6 * s_oh[T - W :].mean(axis=0) + 0.4 * s_oh.mean(axis=0))
        ctx.special_weights = 0.3 + 0.4 * sf + 0.5 * _due_score(sg.ratio)
        ctx.special_status = [gap_status(r) for r in sg.ratio]
    return ctx


# --------------------------------------------------------------------------- shared helpers
def pattern_violations(ctx: Context, nums: list[int]) -> list[str]:
    k = ctx.k
    even = sum(n % 2 == 0 for n in nums)
    high = sum(n > ctx.game.low_max for n in nums)
    s = sum(nums)
    out = []
    if even == 0:
        out.append("Toàn số lẻ")
    elif even == k:
        out.append("Toàn số chẵn")
    if high == 0:
        out.append("Toàn số thấp")
    elif high == k:
        out.append("Toàn số cao")
    run = max_run(nums)
    if run >= 4:
        out.append("≥4 số liên tiếp")
    if not ctx.sum_lo <= s <= ctx.sum_hi:
        out.append("Tổng ngoài vùng 70%")
    tails = np.bincount([n % 10 for n in nums], minlength=10)
    if tails.max() >= 4:
        out.append("≥4 số cùng đuôi")
    if tuple(sorted(nums)) in ctx.past:
        out.append("Trùng kết quả lịch sử")
    return out


def _fmt(nums) -> str:
    return ", ".join(f"{n:02d}" for n in nums)


def describe(ctx: Context, nums: list[int], special: int | None, extra: list[str] | None = None) -> dict:
    k = ctx.k
    even = sum(n % 2 == 0 for n in nums)
    high = sum(n > ctx.game.low_max for n in nums)
    s = sum(nums)
    in_zone = ctx.sum_lo <= s <= ctx.sum_hi
    due = [n for n in nums if ctx.gap_status[n - 1] == "due"]
    overdue = [n for n in nums if ctx.gap_status[n - 1] == "overdue"]
    hot = [n for n in nums if n in ctx.hot]
    run = max_run(nums)

    parts = [
        f"Chẵn/Lẻ {even}:{k - even}",
        f"Cao/Thấp {high}:{k - high}",
        f"Tổng {s} ({'trong' if in_zone else 'ngoài'} vùng 70% lịch sử {ctx.sum_lo}-{ctx.sum_hi})",
    ]
    if due:
        parts.append(f"chứa {len(due)} số đang ở chu kỳ rơi ({_fmt(due)})")
    if hot:
        parts.append(f"{len(hot)} số nóng ({_fmt(hot)})")
    if overdue:
        parts.append(f"{len(overdue)} số gan ({_fmt(overdue)})")
    if run >= 2:
        parts.append(f"có {run} số liên tiếp")
    if special is not None and ctx.special_status:
        st = ctx.special_status[special - 1]
        parts.append(f"ĐB {special:02d} " + {"due": "đang ở chu kỳ rơi", "overdue": "đang gan", "fresh": "vừa về gần đây"}[st])
    if extra:
        parts.extend(extra)

    return {
        "explanation": ", ".join(parts),
        "stats": {
            "even": even, "odd": k - even, "high": high, "low": k - high, "sum": s, "sum_in_zone": in_zone,
            "due": due, "overdue": overdue, "hot": hot, "max_run": run,
        },
    }


def _pick_special(ctx: Context, rng: np.random.Generator, weighted: bool) -> int | None:
    if not ctx.game.special_max:
        return None
    if weighted and ctx.special_weights is not None:
        p = ctx.special_weights / ctx.special_weights.sum()
        return int(rng.choice(ctx.game.special_max, p=p) + 1)
    return int(rng.integers(1, ctx.game.special_max + 1))


def _sample(rng: np.random.Generator, N: int, k: int, p: np.ndarray | None = None) -> list[int]:
    return sorted(int(x) + 1 for x in rng.choice(N, size=k, replace=False, p=p))


# --------------------------------------------------------------------------- mode 1: weighted
def number_weights(ctx: Context) -> np.ndarray:
    freq = _minmax(0.6 * ctx.freq_window + 0.4 * ctx.freq_all)
    return 0.25 + 0.45 * freq + 0.55 * _due_score(ctx.gap_ratio)


def predict_weighted(ctx: Context, count: int, rng: np.random.Generator) -> tuple[list[dict], dict]:
    w = number_weights(ctx)
    p = w / w.sum()
    wn = _minmax(w)
    seen: set[tuple] = set()
    tickets = []
    for _ in range(count * 200):
        nums = _sample(rng, ctx.N, ctx.k, p)
        t = tuple(nums)
        if t in seen or t in ctx.past:
            continue
        seen.add(t)
        special = _pick_special(ctx, rng, weighted=True)
        score = float(np.mean(wn[np.array(nums) - 1]) * 100)
        tickets.append({"numbers": nums, "special_num": special, "score": round(score, 1),
                        **describe(ctx, nums, special, [f"trọng số TB {score:.0f}/100"])})
        if len(tickets) >= count:
            break
    top = np.argsort(-w)[:10]
    meta = {
        "description": "Trọng số = 0.25 + 0.45·tần suất (chuẩn hoá) + 0.55·điểm chu kỳ (đỉnh khi độ trễ hiện tại ≈ độ trễ TB).",
        "top_weighted": [{"number": int(j + 1), "weight": round(float(p[j]) * 100, 2), "status": ctx.gap_status[j]} for j in top],
    }
    tickets.sort(key=lambda t: -t["score"])
    return tickets, meta


# --------------------------------------------------------------------------- mode 2: balanced
def structure_score(ctx: Context, nums: list[int]) -> float:
    mu, sd = theoretical_sum(ctx.game)
    even = sum(n % 2 == 0 for n in nums)
    high = sum(n > ctx.game.low_max for n in nums)
    k = ctx.k
    score = 100 - 18 * abs(sum(nums) - mu) / sd - 7 * abs(2 * even - k) - 7 * abs(2 * high - k) - 6 * (max_run(nums) - 1)
    return max(0.0, min(100.0, score))


def predict_balanced(ctx: Context, count: int, rng: np.random.Generator) -> tuple[list[dict], dict]:
    rejected: dict[str, int] = {}
    attempts = 0
    seen: set[tuple] = set()
    tickets = []
    while len(tickets) < count and attempts < 50_000:
        attempts += 1
        nums = _sample(rng, ctx.N, ctx.k)
        bad = pattern_violations(ctx, nums)
        if bad:
            for r in bad:
                rejected[r] = rejected.get(r, 0) + 1
            continue
        t = tuple(nums)
        if t in seen:
            continue
        seen.add(t)
        special = _pick_special(ctx, rng, weighted=False)
        score = structure_score(ctx, nums)
        tickets.append({"numbers": nums, "special_num": special, "score": round(score, 1),
                        **describe(ctx, nums, special, ["vượt qua toàn bộ bộ lọc phân phối"])})
    meta = {
        "description": "Sinh ngẫu nhiên đều, loại bỏ: toàn chẵn/lẻ, toàn cao/thấp, ≥4 số liên tiếp, ≥4 số cùng đuôi, "
                       f"tổng ngoài vùng 70% ({ctx.sum_lo}-{ctx.sum_hi}), trùng kết quả cũ.",
        "attempts": attempts,
        "accepted": len(tickets),
        "acceptance_rate": round(100 * len(tickets) / attempts, 1) if attempts else 0,
        "rejected": sorted(({"reason": k, "count": v} for k, v in rejected.items()), key=lambda x: -x["count"]),
        "sum_zone": [ctx.sum_lo, ctx.sum_hi],
    }
    tickets.sort(key=lambda t: -t["score"])
    return tickets, meta


# --------------------------------------------------------------------------- mode 3: ML
FEATURES = ["rate_5", "rate_10", "rate_20", "rate_all", "gap", "avg_gap", "gap_ratio", "in_last_draw", "markov"]


def build_ml_dataset(oh: np.ndarray, picks: int, warmup: int = 5):
    """Walk-forward feature construction (no look-ahead).

    X[i] are features for draw t = warmup+i computed only from draws < t.
    The final row of X (t = T) is the feature set for the NEXT, unknown draw.
    """
    T, N = oh.shape
    prior = N / picks - 1
    p0 = picks / N
    last = np.full(N, -1)
    cnt = np.zeros(N)
    gap_sum = np.zeros(N)
    gap_n = np.zeros(N)
    C = np.zeros((N, N))     # transition counts i(t-1) -> j(t)
    Ni = np.zeros(N)
    X, y = [], []
    for t in range(T + 1):
        if t >= warmup:
            def rate(n):
                return oh[max(0, t - n) : t].mean(axis=0)
            gap = np.where(last >= 0, t - 1 - last, t).astype(float)
            avg = (gap_sum + 2 * prior) / (gap_n + 2)
            prev = np.flatnonzero(oh[t - 1])
            markov = ((C[prev] + p0) / (Ni[prev][:, None] + 1)).mean(axis=0)
            X.append(np.column_stack([rate(5), rate(10), rate(20), cnt / t, gap, avg, (gap + 1) / (avg + 1), oh[t - 1], markov]))
            if t < T:
                y.append(oh[t])
        if t == T:
            break
        cur = np.flatnonzero(oh[t])
        seen = cur[last[cur] >= 0]
        gap_sum[seen] += t - last[seen] - 1
        gap_n[seen] += 1
        last[cur] = t
        cnt[cur] += 1
        if t > 0:
            prev = np.flatnonzero(oh[t - 1])
            C[np.ix_(prev, cur)] += 1
            Ni[prev] += 1
    return np.array(X), np.array(y)


_MODEL_CACHE: dict[str, dict] = {}


def _train(oh: np.ndarray, picks: int) -> dict:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import roc_auc_score

    key = hashlib.sha1(oh.tobytes() + bytes([picks]) + str(oh.shape).encode()).hexdigest()
    if key in _MODEL_CACHE:
        return _MODEL_CACHE[key]

    X, y = build_ml_dataset(oh, picks)
    n_lab = y.shape[0]
    N, F = X.shape[1], X.shape[2]
    make = lambda: RandomForestClassifier(  # noqa: E731
        n_estimators=200, max_depth=5, min_samples_leaf=5, class_weight="balanced_subsample",
        random_state=42, n_jobs=1,
    )

    # time-ordered hold-out benchmark (last 20% of draws)
    split = max(10, int(n_lab * 0.8))
    auc = hit = None
    if n_lab - split >= 3:
        m = make().fit(X[:split].reshape(-1, F), y[:split].ravel())
        prob = m.predict_proba(X[split:n_lab].reshape(-1, F))[:, 1].reshape(-1, N)
        truth = y[split:]
        try:
            auc = float(roc_auc_score(truth.ravel(), prob.ravel()))
        except ValueError:
            auc = None
        topk = np.argsort(-prob, axis=1)[:, :picks]
        hit = float(np.mean([truth[i, topk[i]].sum() for i in range(truth.shape[0])]))

    model = make().fit(X[:n_lab].reshape(-1, F), y.ravel())
    prob_next = model.predict_proba(X[-1])[:, 1]
    result = {
        "prob": prob_next,
        "markov": X[-1][:, FEATURES.index("markov")],
        "importances": model.feature_importances_,
        "samples": int(n_lab * N),
        "auc": auc,
        "hit": hit,
        "test_draws": int(max(0, n_lab - split)),
    }
    if len(_MODEL_CACHE) > 16:
        _MODEL_CACHE.clear()
    _MODEL_CACHE[key] = result
    return result


def predict_ml(ctx: Context, count: int, rng: np.random.Generator) -> tuple[list[dict], dict]:
    T = ctx.draws.shape[0]
    if T < MIN_DRAWS_ML:
        raise PredictionError(f"Chế độ ML cần tối thiểu {MIN_DRAWS_ML} kỳ quay (hiện có {T})")
    model = _train(ctx.oh, ctx.k)
    prob, mk = model["prob"], model["markov"]
    blend = 0.75 * prob / prob.mean() + 0.25 * mk / mk.mean()
    blend = np.clip(blend, 1e-6, None)
    log_b = np.log(blend)

    # Candidate pool: sharpened sampling + soft pattern filter, then rank by model score
    p = blend**2 / (blend**2).sum()
    pool: dict[tuple, float] = {}
    for _ in range(4000):
        nums = _sample(rng, ctx.N, ctx.k, p)
        t = tuple(nums)
        if t in pool or t in ctx.past:
            continue
        bad = pattern_violations(ctx, nums)
        if any(b in ("Toàn số lẻ", "Toàn số chẵn", "≥4 số liên tiếp", "Toàn số thấp", "Toàn số cao") for b in bad):
            continue
        s = sum(nums)
        bonus = (0.15 if ctx.sum_lo <= s <= ctx.sum_hi else 0) + (0.1 if abs(2 * sum(n % 2 == 0 for n in nums) - ctx.k) <= 2 else 0)
        pool[t] = float(log_b[np.array(nums) - 1].mean()) + bonus
    if not pool:
        raise PredictionError("Không sinh được bộ số ứng viên")

    ranked = sorted(pool.items(), key=lambda kv: -kv[1])
    scores = np.array([v for _, v in ranked])
    # diversity: limit shared numbers between selected tickets
    chosen: list[tuple] = []
    for max_overlap in (ctx.k - 3, ctx.k - 2, ctx.k - 1):
        for t, _ in ranked:
            if len(chosen) >= count:
                break
            if t in chosen:
                continue
            if all(len(set(t) & set(c)) <= max_overlap for c in chosen):
                chosen.append(t)
        if len(chosen) >= count:
            break

    tickets = []
    base = ctx.k / ctx.N
    for t in chosen:
        nums = list(t)
        raw = pool[t]
        pct = float((scores <= raw).mean() * 100)
        mean_p = float(prob[np.array(nums) - 1].mean())
        special = _pick_special(ctx, rng, weighted=True)
        tickets.append({
            "numbers": nums, "special_num": special, "score": round(pct, 1),
            **describe(ctx, nums, special, [f"xác suất RF TB {mean_p * 100:.1f}% (ngẫu nhiên {base * 100:.1f}%)",
                                            f"xếp hạng top {100 - pct:.1f}% trong {len(pool)} ứng viên"]),
        })

    order = np.argsort(-prob)[:12]
    meta = {
        "description": "Random Forest học trên đặc trưng walk-forward (tần suất 5/10/20/toàn bộ kỳ, độ trễ, tỷ lệ chu kỳ, "
                       "xác suất chuyển trạng thái Markov). Điểm số kết hợp 75% RF + 25% Markov, sau đó lấy mẫu "
                       "≈4000 bộ ứng viên, lọc cấu trúc và xếp hạng.",
        "training_samples": model["samples"],
        "test_draws": model["test_draws"],
        "test_auc": None if model["auc"] is None else round(model["auc"], 3),
        "hit_at_k": None if model["hit"] is None else round(model["hit"], 2),
        "baseline_hit_at_k": round(ctx.k * ctx.k / ctx.N, 2),
        "candidates": len(pool),
        "feature_importances": sorted(
            ({"feature": f, "importance": round(float(v), 3)} for f, v in zip(FEATURES, model["importances"])),
            key=lambda x: -x["importance"],
        ),
        "top_numbers": [
            {"number": int(j + 1), "prob": round(float(prob[j]) * 100, 2), "markov": round(float(mk[j]) * 100, 2)}
            for j in order
        ],
        "note": "AUC ≈ 0.5 và hit@k ≈ baseline nghĩa là mô hình không dự đoán tốt hơn ngẫu nhiên — đúng bản chất xổ số.",
    }
    return tickets, meta


# --------------------------------------------------------------------------- facade
def generate(game: GameConfig, df: pd.DataFrame, mode: str, count: int, window: int, seed: int | None = None) -> dict:
    ctx = build_context(game, df, window)
    rng = np.random.default_rng(seed)
    fn = {"weighted": predict_weighted, "balanced": predict_balanced, "ml": predict_ml}[mode]
    tickets, meta = fn(ctx, count, rng)
    return {
        "game": game.key,
        "mode": mode,
        "mode_label": MODE_LABELS[mode],
        "window": ctx.window,
        "based_on_draws": int(ctx.draws.shape[0]),
        "tickets": tickets,
        "meta": meta,
        "disclaimer": "Kết quả xổ số là ngẫu nhiên. Bộ số gợi ý chỉ mang tính tham khảo thống kê, không đảm bảo trúng thưởng.",
    }


__all__ = ["generate", "PredictionError", "MODE_LABELS", "build_ml_dataset", "pattern_violations"]
