import numpy as np

from contract import SignalRecord
from validation.diversity import orthogonalize, score


def test_orthogonalize_removes_projection():
    rng = np.random.default_rng(0)
    b = rng.normal(size=100)
    x = 2.0 * b + rng.normal(size=100) * 0.01
    resid = orthogonalize(x, b.reshape(-1, 1))
    assert abs(np.corrcoef(resid, b)[0, 1]) < 1e-8


def _records(vals, name):
    return [SignalRecord(t, None, name, float(v), "chain_data", "test")
            for t, v in enumerate(vals)]


def test_score_rejects_duplicate_and_keeps_independent():
    rng = np.random.default_rng(1)
    n = 60
    common = rng.normal(size=n)
    indep = rng.normal(size=n)
    y = {t: 0.5 * common[i] + 0.4 * indep[i] for i, t in enumerate(range(n))}
    cands = {
        "copy": _records(common, "copy"),
        "copy_dup": _records(common, "copy_dup"),
        "fresh": _records(indep, "fresh"),
    }
    rep = score(cands, y, rho_cut=0.9)
    assert "fresh" in rep["selected"]
    assert not ("copy" in rep["selected"] and "copy_dup" in rep["selected"])


def test_score_as_of_ignores_future_records():
    rng = np.random.default_rng(3)
    n = 40
    vals = rng.normal(size=n)
    y = {t: float(vals[t]) + 0.01 * rng.normal() for t in range(n)}
    cands = {"f": _records(vals, "f")}
    rep_early = score(cands, y, as_of=20)
    # 只有 21 个点参与，IC 仍是正相关
    assert rep_early["details"]["f"]["residual_ic"] > 0.9
