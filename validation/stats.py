"""统计显著性：符号翻转置换检验（numpy 实现，不依赖 scipy）。"""
import numpy as np


def sign_flip_p_value(samples, n_perm: int = 2000, seed: int = 0) -> float:
    """H0: 均值 = 0；双侧符号翻转置换 p 值。"""
    arr = np.asarray(samples, dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n == 0:
        return 1.0
    obs = float(arr.mean())
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(n_perm, n))
    perm = (signs * arr).mean(axis=1)
    return float((np.abs(perm) >= abs(obs)).mean())


def summarize_returns(returns, n_perm: int = 2000, seed: int = 0) -> dict:
    arr = np.asarray(returns, dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n < 2:
        return {"n": int(n), "mean_daily": 0.0, "t_stat": 0.0, "p_value": 1.0}
    mean = float(arr.mean())
    std = float(arr.std(ddof=1))
    t = mean / (std / np.sqrt(n)) if std > 0 else 0.0
    return {"n": int(n), "mean_daily": round(mean, 6), "t_stat": round(t, 3),
            "p_value": round(sign_flip_p_value(arr, n_perm, seed), 4)}
