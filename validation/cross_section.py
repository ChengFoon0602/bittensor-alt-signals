"""多 netuid 横截面验证：因子在子网间的排序是否预测次日 alpha 收益。

对每个交易日 t，用 t 日可得因子在 N 个子网间计算 Spearman 秩相关 IC，与
t→t+1 的 alpha 次日收益对齐；汇总 mean IC / ICIR / t-stat 与符号翻转置换 p 值。
PIT：因子只取 t 日（含）之前的值，收益只用 t+1 的数据。
"""
import argparse
import json

import numpy as np

from adapters import taoswap
from contract import parse_ts
from validation.diversity import pearson
from validation.stats import sign_flip_p_value


def _rank(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x)
    ranks = np.empty_like(order, dtype=float)
    ranks[order] = np.arange(len(x), dtype=float)
    return ranks


def default_netuids(n: int = 20) -> list[int]:
    """按 24h 成交量取活跃子网（排除 root 0）。"""
    rows = taoswap.subnets()
    rows = [r for r in rows if r.get("id") not in (0, None)
            and float(r.get("volume_24h_usd") or 0) > 0]
    rows.sort(key=lambda r: float(r.get("volume_24h_usd") or 0), reverse=True)
    return [int(r["id"]) for r in rows[:n]]


def build_panel(netuids: list[int], days: int = 60):
    """返回 (factors[factor][ts][netuid], returns[ts][netuid])。"""
    closes: dict[int, dict[int, float]] = {}
    factors: dict[str, dict[int, dict[int, float]]] = {}

    def put(f: str, ts: int, netuid: int, v: float) -> None:
        factors.setdefault(f, {}).setdefault(ts, {})[netuid] = v

    for n in netuids:
        ohlcv = taoswap.alpha_ohlcv(n, days)
        c = {int(r["time"]): float(r["close"]) for r in ohlcv}
        closes[n] = c
        ts = sorted(c)
        for i in range(3, len(ts)):
            put("momentum_3d", ts[i], n, c[ts[i]] / c[ts[i - 3]] - 1.0)
        for i in range(7, len(ts)):
            put("momentum_7d", ts[i], n, c[ts[i]] / c[ts[i - 7]] - 1.0)
        for row in taoswap.daily_history(n, days):
            t = parse_ts(row.get("date"))
            for k, v in row.items():
                if k == "date" or v is None or isinstance(v, bool):
                    continue
                if isinstance(v, (int, float)):
                    put(k, t, n, float(v))

    returns: dict[int, dict[int, float]] = {}
    for n, c in closes.items():
        ts = sorted(c)
        for i in range(len(ts) - 1):
            returns.setdefault(ts[i], {})[n] = c[ts[i + 1]] / c[ts[i]] - 1.0
    return factors, returns


def rank_ic_series(factor_panel: dict[int, dict[int, float]],
                   returns: dict[int, dict[int, float]],
                   min_assets: int = 5) -> tuple[list[int], list[float]]:
    dates, ics = [], []
    for t in sorted(set(factor_panel) & set(returns)):
        common = sorted(set(factor_panel[t]) & set(returns[t]))
        if len(common) < min_assets:
            continue
        x = _rank(np.array([factor_panel[t][n] for n in common]))
        y = _rank(np.array([returns[t][n] for n in common]))
        dates.append(t)
        ics.append(pearson(x, y))
    return dates, ics


def summarize_ic(ics: list[float], n_perm: int = 2000, seed: int = 0) -> dict:
    arr = np.array(ics, dtype=float)
    n = len(arr)
    if n < 3:
        return {"n_dates": n, "mean_ic": 0.0, "icir": 0.0, "t_stat": 0.0, "p_value": 1.0}
    mean = float(arr.mean())
    std = float(arr.std(ddof=1))
    icir = mean / std if std > 0 else 0.0
    t = mean / (std / np.sqrt(n)) if std > 0 else 0.0
    return {"n_dates": n, "mean_ic": round(mean, 4), "icir": round(icir, 3),
            "t_stat": round(t, 3), "p_value": round(sign_flip_p_value(arr, n_perm, seed), 4)}


def run(netuids: list[int], days: int = 60, min_assets: int = 5) -> dict:
    factors, returns = build_panel(netuids, days)
    out = {}
    for f, panel in factors.items():
        dates, ics = rank_ic_series(panel, returns, min_assets=min_assets)
        s = summarize_ic(ics)
        s["ic_series"] = [round(v, 4) for v in ics]
        out[f] = s
    ranked = sorted(out.items(),
                    key=lambda kv: (abs(kv[1]["mean_ic"]), -kv[1]["p_value"]), reverse=True)
    return {"netuids": netuids, "days": days,
            "factors": dict(ranked)}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--netuids", type=str, default="",
                   help="逗号分隔的 netuid；留空则按 24h 成交量取活跃子网")
    p.add_argument("--n", type=int, default=20)
    p.add_argument("--days", type=int, default=60)
    a = p.parse_args()
    netuids = ([int(x) for x in a.netuids.split(",") if x.strip()]
               if a.netuids else default_netuids(a.n))
    res = run(netuids, a.days)
    print(f"cross-section netuids={len(netuids)}: {netuids}")
    for f, s in res["factors"].items():
        print(f"  {f:20s} meanIC={s['mean_ic']:+.3f} ICIR={s['icir']:+.2f} "
              f"t={s['t_stat']:+.2f} p={s['p_value']:.3f} n={s['n_dates']}")
    print(json.dumps({"netuids": netuids}, ensure_ascii=False))


if __name__ == "__main__":
    main()
