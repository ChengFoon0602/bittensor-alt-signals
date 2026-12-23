from pathlib import Path

import numpy as np
import pit_store
from validation.walkforward import prepare_dataset, run

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_walkforward_is_causal():
    rng = np.random.default_rng(2)
    n = 40
    ts = [1000 + i * 86400 for i in range(n)]
    f = {t: float(rng.normal()) for t in ts}
    target = {t: f[t] * 1e-4 + rng.normal() * 1e-4 for t in ts[:-1]}

    r1 = run({"f": f}, target, ts, min_train=5)
    cut = ts[20]
    f2 = {t: (v if t <= cut else float(rng.normal())) for t, v in f.items()}
    target2 = {t: (v if t <= cut else float(rng.normal())) for t, v in target.items()}
    r2 = run({"f": f2}, target2, ts, min_train=5)

    i = r1["test_dates"].index(cut)
    assert r1["strategy"][:i + 1] == r2["strategy"][:i + 1]
    assert r1["baseline"][:i + 1] == r2["baseline"][:i + 1]


def test_fixture_pipeline(tmp_path, monkeypatch):
    monkeypatch.setattr(pit_store, "STORE_DIR", FIXTURE_DIR)
    factors, target, ts = prepare_dataset(13)
    assert "alpha_close" not in factors
    assert any(k.startswith("momentum_") for k in factors)
    res = run(factors, target, ts)
    assert len(res["test_dates"]) > 0
    assert sum(res["selection_counts"].values()) > 0
    assert res["metrics"]["strategy"]["total_return"] != 0
