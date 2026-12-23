from adapters.investing88 import daily_factors


def _row(uid, date, asset, vopen, vclose):
    return {"uid": uid, "hotkey": "hk", "date": date, "asset": asset,
            "value_open": vopen, "value_close": vclose, "swap_open": vopen,
            "swap_close": vclose}


def test_daily_factors_compute_returns_and_breadth():
    rows = [
        _row(1, "2026-12-01", 1, 100.0, 100.0),
        _row(2, "2026-12-01", 1, 100.0, 100.0),
        # day 2: miner1 +10%, miner2 -5%
        _row(1, "2026-12-02", 1, 100.0, 110.0),
        _row(2, "2026-12-02", 1, 100.0, 95.0),
    ]
    recs = daily_factors(rows)
    day1 = {r.factor_name: r for r in recs if r.timestamp == 1796083200}
    day2 = {r.factor_name: r for r in recs if r.timestamp == 1796169600}
    # day 1 lacks prior close → no returns, only miner count & dispersion omitted
    assert "inv_breadth_a1" not in day1
    assert day1["inv_miners"].value == 2.0
    assert day2["inv_breadth_a1"].value == 0.5
    assert abs(day2["inv_ret_med_a1"].value - 0.025) < 1e-9
    assert day2["inv_miners"].value == 2.0
    assert all(r.netuid == 88 and r.provenance == "subnet_output"
               for r in recs if r.factor_name.startswith("inv_"))


def test_daily_factors_separate_assets():
    rows = [
        _row(1, "2026-12-01", 0, 2000.0, 2000.0),
        _row(2, "2026-12-01", 0, 2000.0, 2000.0),
        _row(1, "2026-12-01", 1, 100.0, 100.0),
        _row(2, "2026-12-01", 1, 100.0, 100.0),
        _row(1, "2026-12-02", 0, 2000.0, 2010.0),   # +0.5%
        _row(2, "2026-12-02", 0, 2000.0, 1990.0),   # -0.5%
        _row(1, "2026-12-02", 1, 100.0, 120.0),     # +20%
        _row(2, "2026-12-02", 1, 100.0, 110.0),     # +10%
    ]
    recs = [r for r in daily_factors(rows) if r.timestamp == 1796169600]
    by_name = {r.factor_name: r for r in recs}
    assert abs(by_name["inv_ret_med_a0"].value) < 1e-9
    assert abs(by_name["inv_ret_med_a1"].value - 0.15) < 1e-9
    assert by_name["inv_breadth_a1"].value == 1.0
