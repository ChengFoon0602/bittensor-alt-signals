from validation.cross_section import rank_ic_series, summarize_ic


def test_rank_ic_series_perfect():
    t1 = 100
    fp = {t1: {1: 3.0, 2: 2.0, 3: 1.0}}
    ret = {t1: {1: 0.03, 2: 0.02, 3: -0.01}}
    dates, ics = rank_ic_series(fp, ret, min_assets=3)
    assert dates == [t1]
    assert ics[0] > 0.99


def test_summarize_ic_t_stat():
    ics = [0.2, 0.3, 0.25, 0.15, 0.2]
    s = summarize_ic(ics, n_perm=500)
    assert s["n_dates"] == 5
    assert s["mean_ic"] > 0
    assert s["p_value"] < 0.1
