"""抗同质化评分：候选因子需同时满足预测力与独立性。"""
from typing import Iterable

import numpy as np

from contract import SignalRecord


def pearson(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 2 or np.std(a) == 0 or np.std(b) == 0:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def orthogonalize(x: np.ndarray, basis: np.ndarray) -> np.ndarray:
    """对已有因子正交化，返回残差（独立信息）。"""
    if basis.size == 0:
        return x
    B = np.column_stack([np.ones(len(x)), *basis.T])
    coef, *_ = np.linalg.lstsq(B, x, rcond=None)
    return x - B @ coef


def score(candidates: dict[str, list[SignalRecord]],
          target: dict[int, float], rho_cut: float = 0.7,
          as_of: int | None = None) -> dict:
    """按 timestamp 对齐 → 计算 IC → 逐个检查与已入选因子的相关性。

    注意：默认使用全部样本，是描述性统计，不能当交易信号选择依据。
    用于回测/报告时必须传 as_of（只用 as_of 及以前的数据），或改用
    validation.walkforward.run 内置的逐日 train-only 选择，否则会产生前视偏差。
    """
    candidates = {name: [r for r in rs if as_of is None or r.timestamp <= as_of]
                  for name, rs in candidates.items()}
    timestamps = sorted(set.intersection(*(set(r.timestamp for r in rs)
                                           for rs in candidates.values())))
    aligned = {name: np.array([next(r.value for r in rs if r.timestamp == t)
                               for t in timestamps])
               for name, rs in candidates.items()}
    y = np.array([target[t] for t in timestamps])
    selected: list[str] = []
    report = {}
    # IC 用秩相关（Spearman），避免极值主导；依赖 numpy，无需 scipy
    def rank(x: np.ndarray) -> np.ndarray:
        order = np.argsort(x)
        ranks = np.empty_like(order, dtype=float)
        ranks[order] = np.arange(len(x), dtype=float)
        return ranks

    for name, vals in aligned.items():
        resid = orthogonalize(vals, np.column_stack([aligned[s] for s in selected])
                              if selected else np.array([]).reshape(len(vals), 0))
        ic = pearson(rank(resid), rank(y))
        rho_max = max((abs(pearson(resid, aligned[s])) for s in selected), default=0.0)
        independent = rho_max < rho_cut
        report[name] = {"residual_ic": round(ic, 4), "rho_max": round(rho_max, 4),
                        "independent": independent,
                        "selected": independent and ic > 0}
        if report[name]["selected"]:
            selected.append(name)
    return {"selected": selected, "details": report}


if __name__ == "__main__":
    # 自检：用合成数据验证正交化与筛选逻辑
    rng = np.random.default_rng(0)
    n = 200
    ts = list(range(n))
    common = rng.normal(size=n)
    indep = rng.normal(size=n)
    yv = {t: float(0.5 * common[i] + 0.3 * indep[i]) for i, t in enumerate(ts)}
    cands = {
        "copy": [SignalRecord(t, None, "copy", float(common[i]), "chain_data", "test")
                 for i, t in enumerate(ts)],
        "copy_dup": [SignalRecord(t, None, "copy_dup", float(common[i]), "chain_data", "test")
                     for i, t in enumerate(ts)],
        "fresh": [SignalRecord(t, None, "fresh", float(indep[i]), "subnet_output", "test")
                  for i, t in enumerate(ts)],
    }
    import json
    print(json.dumps(score(cands, yv), indent=2))
