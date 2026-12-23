import numpy as np

from validation.stats import sign_flip_p_value, summarize_returns


def test_sign_flip_detects_positive_mean():
    rng = np.random.default_rng(0)
    x = rng.normal(1.0, 0.2, size=60)
    assert sign_flip_p_value(x, n_perm=500) < 0.01


def test_sign_flip_null_not_significant():
    rng = np.random.default_rng(1)
    x = rng.normal(0.0, 1.0, size=60)
    assert sign_flip_p_value(x, n_perm=500) > 0.01


def test_summarize_returns():
    s = summarize_returns([0.01, -0.005, 0.02, 0.0, 0.015], n_perm=200)
    assert s["n"] == 5
    assert s["mean_daily"] > 0
    assert s["t_stat"] > 0
