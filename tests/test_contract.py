import datetime as dt

from contract import SignalRecord, parse_ts


def test_parse_ts_int_and_str_passthrough():
    assert parse_ts(1797984000) == 1797984000
    assert parse_ts("1797984000") == 1797984000


def test_parse_ts_iso_is_utc():
    expect = int(dt.datetime(2026, 12, 9, tzinfo=dt.timezone.utc).timestamp())
    assert parse_ts("2026-12-09") == expect
    assert parse_ts("2026-12-09T12:00:00Z") == expect + 12 * 3600


def test_parse_ts_invalid_is_zero():
    assert parse_ts(None) == 0
    assert parse_ts("not-a-date") == 0


def test_record_roundtrip():
    r = SignalRecord(1797984000, 13, "alpha_close", 1.5, "chain_data", "taoswap")
    d = r.to_dict()
    assert SignalRecord(**d) == r
