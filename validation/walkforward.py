"""Walk-forward 净值对照：基线（买入持有 alpha）vs 因子择时。

PIT 纪律：第 t 日的仓位只用第 t 日收盘可得的因子决定，赚取 t→t+1 的收益；
训练只用 t 之前的样本，绝不越界。摩擦成本按每次换仓双边计，参数可调。
回测只读 pit_store 里落盘的快照，不触发网络请求。
"""
from collections import defaultdict
from typing import Any

import numpy as np

import pit_store
from validation.diversity import pearson
from validation.stats import summarize_returns


def _rank(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x)
    ranks = np.empty_like(order, dtype=float)
    ranks[order] = np.arange(len(x), dtype=float)
    return ranks


def prepare_dataset(netuid: int, days: int | None = None, momentum_lb: int = 3,
                    store_name: str | None = None,
                    extra_stores: tuple[str, ...] = ("desearch_22", "investing_88")) -> tuple[dict, dict, list[int]]:
    """从 PIT store 读取已落盘快照，构造 (factors, target, ts)。

    target[t] = close[t+1]/close[t]-1；回测过程绝不回看未来。
    days 为 None 时使用 store 中的全部样本；否则只取最近的 days 个交易日。
    extra_stores 中的因子（SN22 Desearch 社媒因子、SN88 Investing88 基金净值因子）
    按时间戳对齐后并入候选池。
    """
    name = store_name or f"taoswap_{netuid}"
    recs = pit_store.read(name)
    if not recs:
        raise FileNotFoundError(
            f"PIT store 为空: {name}（先在线运行一次 demo.py 拉取并落盘）")

    closes: dict[int, float] = {}
    factors: dict[str, dict[int, float]] = defaultdict(dict)
    for r in recs:
        if r.factor_name == "alpha_close":
            closes[r.timestamp] = r.value
        else:
            factors[r.factor_name][r.timestamp] = r.value
    existing = set(factors)
    for extra_name in extra_stores:
        for r in pit_store.read(extra_name):
            if r.factor_name in existing:
                continue
            factors[r.factor_name][r.timestamp] = r.value

    ts = sorted(closes)
    if days is not None and len(ts) > days:
        ts = ts[-days:]
    target = {ts[i]: closes[ts[i + 1]] / closes[ts[i]] - 1.0 for i in range(len(ts) - 1)}
    # 动量因子（PIT：close[t] 当日可得）
    for i in range(momentum_lb, len(ts)):
        factors[f"momentum_{momentum_lb}d"][ts[i]] = closes[ts[i]] / closes[ts[i - momentum_lb]] - 1.0
    return dict(factors), target, ts


def _corr_on_common(fa: dict[int, float], fb: dict[int, float], train: list[int]) -> float:
    common = [s for s in train if s in fa and s in fb]
    if len(common) < 3:
        return 0.0
    a = np.array([fa[s] for s in common])
    b = np.array([fb[s] for s in common])
    return abs(pearson(a, b))


def _pick_factors(factors: dict[str, dict[int, float]], target: dict[int, float],
                  train: list[int], t: int, factor_names: list[str],
                  min_train: int, rho_cut: float, topk: int) -> tuple[float, list[str], dict[str, float]]:
    """只用 t 之前的训练样本：秩相关 IC + 独立性筛选，返回 (score, selected, ics)。"""
    ics: dict[str, float] = {}
    for f in factor_names:
        if t not in factors[f]:
            continue
        pairs = [(factors[f][s], target[s]) for s in train if s in factors[f]]
        if len(pairs) < min_train:
            continue
        xs = _rank(np.array([p[0] for p in pairs]))
        ys = _rank(np.array([p[1] for p in pairs]))
        ics[f] = pearson(xs, ys)
    if not ics:
        return 0.0, [], {}

    ordered = sorted(ics.items(), key=lambda kv: abs(kv[1]), reverse=True)
    selected: list[str] = []
    for f, _ in ordered:
        if any(_corr_on_common(factors[f], factors[s], train) >= rho_cut for s in selected):
            continue
        selected.append(f)
        if len(selected) >= topk:
            break

    score = 0.0
    for f in selected:
        arr = np.array([factors[f][s] for s in train if s in factors[f]])
        mu, sd = arr.mean(), arr.std() or 1.0
        z = (factors[f][t] - mu) / sd
        score += float(np.sign(ics[f]) * z)
    return score, selected, ics


def run(factors: dict[str, dict[int, float]], target: dict[int, float], ts: list[int],
        min_train: int = 5, cost_bps: float = 10.0, topk: int = 1,
        rho_cut: float = 0.9) -> dict[str, Any]:
    """walk-forward 主循环。返回净值序列、绩效指标与逐日选中的因子计数。"""
    usable = [t for t in ts if t in target]
    factor_names = [f for f, vals in factors.items()
                    if sum(1 for t in usable if t in vals) >= min_train + 3]

    equity_strat = 1.0
    equity_base = 1.0
    prev_pos = 0
    strat_curve, base_curve, test_dates = [], [], []
    trades = 0
    selection_counts: dict[str, int] = defaultdict(int)
    ic_by_factor: dict[str, list[float]] = defaultdict(list)

    for t in usable:
        train = [s for s in usable if s < t]
        if len(train) < min_train:
            continue
        score, selected, ics = _pick_factors(factors, target, train, t, factor_names,
                                             min_train, rho_cut, topk)
        for f, v in ics.items():
            ic_by_factor[f].append(v)
        for f in selected:
            selection_counts[f] += 1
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

    rets = []
    if len(strat_curve) >= 2:
        curve = np.array(strat_curve)
        rets = np.diff(curve) / curve[:-1]

    factor_ic: dict[str, dict[str, float]] = {}
    for f, arr in ic_by_factor.items():
        a = np.array(arr)
        sd = float(a.std(ddof=1)) if len(a) > 1 else 0.0
        factor_ic[f] = {
            "mean_ic": round(float(a.mean()), 4),
            "icir": round(float(a.mean()) / sd, 3) if sd > 0 else 0.0,
            "selected_days": int(selection_counts.get(f, 0)),
            "n_days": int(len(a)),
        }
    corr = _corr_matrix(factors, factor_names)

    return {
        "test_dates": test_dates,
        "strategy": strat_curve,
        "baseline": base_curve,
        "metrics": _metrics(strat_curve, base_curve, trades, cost_bps),
        "significance": summarize_returns(rets),
        "selection_counts": dict(selection_counts),
        "factor_ic": factor_ic,
        "corr": corr,
        "config": {"min_train": min_train, "cost_bps": cost_bps, "topk": topk,
                   "rho_cut": rho_cut, "factors": factor_names},
    }


def _corr_matrix(factors: dict[str, dict[int, float]], names: list[str]) -> dict:
    """候选因子两两相关（描述性，样本内）。"""
    matrix = []
    for f1 in names:
        row = []
        for f2 in names:
            common = sorted(set(factors[f1]) & set(factors[f2]))
            if len(common) < 3:
                rho = 0.0
            else:
                x = np.array([factors[f1][t] for t in common])
                y = np.array([factors[f2][t] for t in common])
                rho = pearson(x, y)
            row.append(round(float(rho), 3))
        matrix.append(row)
    return {"names": names, "matrix": matrix}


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
    f, t, ts = prepare_dataset(13)
    res = run(f, t, ts, min_train=5, cost_bps=10.0)
    print(json.dumps(res["metrics"], indent=2))
    print("test_days:", len(res["test_dates"]))
    print("selection:", json.dumps(res["selection_counts"]))
