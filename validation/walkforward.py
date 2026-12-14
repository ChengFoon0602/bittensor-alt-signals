"""Walk-forward 净值对照：基线（买入持有 alpha）vs 因子择时。

PIT 纪律：第 t 日的仓位只用第 t 日收盘可得的因子决定，赚取 t→t+1 的收益；
训练只用 t 之前的样本，绝不越界。摩擦成本按每次换仓双边计，参数可调。
"""
from collections import defaultdict
from typing import Any

import numpy as np

from adapters import taoswap
from validation.diversity import pearson


def _rank(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x)
    ranks = np.empty_like(order, dtype=float)
    ranks[order] = np.arange(len(x), dtype=float)
    return ranks


def prepare_dataset(netuid: int, days: int, momentum_lb: int = 3) -> tuple[dict, dict, list[int]]:
    """返回 (factors, target, ts)；target[t] = close[t+1]/close[t]-1。"""
    ohlcv = taoswap.alpha_ohlcv(netuid, days)
    closes = {int(r["time"]): float(r["close"]) for r in ohlcv}
    ts = sorted(closes)
    target = {ts[i]: closes[ts[i + 1]] / closes[ts[i]] - 1.0 for i in range(len(ts) - 1)}

    recs = taoswap.to_records(netuid, days)
    factors: dict[str, dict[int, float]] = defaultdict(dict)
    for r in recs:
        if r.factor_name != "alpha_close":  # 价格水平单独转动量
            factors[r.factor_name][r.timestamp] = r.value
    # 动量因子（PIT：close[t] 当日可得）
    for i in range(momentum_lb, len(ts)):
        factors[f"momentum_{momentum_lb}d"][ts[i]] = closes[ts[i]] / closes[ts[i - momentum_lb]] - 1.0
    return dict(factors), target, ts


def run(factors: dict[str, dict[int, float]], target: dict[int, float], ts: list[int],
        min_train: int = 5, cost_bps: float = 10.0, topk: int = 1) -> dict[str, Any]:
    """walk-forward 主循环。返回净值序列与绩效指标。"""
    usable = [t for t in ts if t in target]
    factor_names = [f for f, vals in factors.items() if sum(1 for t in usable if t in vals) >= min_train + 3]

    equity_strat = 1.0
    equity_base = 1.0
    prev_pos = 0
    strat_curve, base_curve, test_dates = [], [], []
    trades = 0

    for t in usable:
        train = [s for s in usable if s < t]
        if len(train) < min_train:
            continue
        # 训练期 rank IC
        ic = {}
        for f in factor_names:
            pairs = [(factors[f][s], target[s]) for s in train if s in factors[f]]
            if len(pairs) >= min_train:
                xs = _rank(np.array([p[0] for p in pairs]))
                ys = _rank(np.array([p[1] for p in pairs]))
                ic[f] = pearson(xs, ys)
        if not ic:
            continue
        # 取 |IC| 最大的 topk 个因子，方向随 IC 符号
        ranked = sorted(ic.items(), key=lambda kv: abs(kv[1]), reverse=True)[:topk]
        score = 0.0
        for f, v in ranked:
            if t in factors[f]:
                arr = np.array([factors[f][s] for s in train if s in factors[f]])
                mu, sd = arr.mean(), arr.std() or 1.0
                z = (factors[f][t] - mu) / sd
                score += np.sign(v) * z
        pos = 1 if score > 0 else 0

        # 换仓成本（双边，按 |Δposition| 计）
        turnover = abs(pos - prev_pos)
        cost = turnover * cost_bps / 10000.0
        r_base = target[t]
        r_strat = pos * target[t] - cost

        equity_base *= (1.0 + r_base)
        equity_strat *= (1.0 + r_strat)
        trades += turnover
        prev_pos = pos
        test_dates.append(t)
        strat_curve.append(round(equity_strat, 6))
        base_curve.append(round(equity_base, 6))

    return {
        "test_dates": test_dates,
        "strategy": strat_curve,
        "baseline": base_curve,
        "metrics": _metrics(strat_curve, base_curve, trades, cost_bps),
        "config": {"min_train": min_train, "cost_bps": cost_bps, "topk": topk,
                   "factors": factor_names},
    }


def _metrics(strat: list[float], base: list[float], trades: int, cost_bps: float) -> dict:
    def stat(curve: list[float]) -> dict:
        if len(curve) < 2:
            return {"total_return": 0.0, "max_dd": 0.0, "sharpe": 0.0}
        rets = np.diff(curve) / np.array(curve[:-1])
        peak = np.maximum.accumulate(curve)
        dd = (np.array(curve) - peak) / peak
        sharpe = rets.mean() / (rets.std() or 1.0) * np.sqrt(252)
        return {"total_return": round(curve[-1] - 1.0, 4),
                "max_dd": round(float(dd.min()), 4),
                "sharpe": round(float(sharpe), 3)}
    return {"strategy": stat(strat), "baseline": stat(base),
            "trades": int(trades), "cost_bps": cost_bps}


if __name__ == "__main__":
    import json
    f, t, ts = prepare_dataset(13, 60)
    res = run(f, t, ts, min_train=5, cost_bps=10.0)
    print(json.dumps(res["metrics"], indent=2))
    print("test_days:", len(res["test_dates"]))
