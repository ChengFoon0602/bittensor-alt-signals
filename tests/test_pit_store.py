import pit_store
from contract import SignalRecord


def _rec(ts, name="a", value=1.0):
    return SignalRecord(ts, 13, name, value, "chain_data", "test")


def test_write_read_as_of(tmp_path, monkeypatch):
    monkeypatch.setattr(pit_store, "STORE_DIR", tmp_path)
    recs = [_rec(300, value=2.0), _rec(100), _rec(200)]
    path = pit_store.write(recs, "demo", fetched_at=999)
    assert path.exists()
    assert [r.timestamp for r in pit_store.read("demo")] == [100, 200, 300]
    assert [r.timestamp for r in pit_store.read("demo", as_of=200)] == [100, 200]
    a = pit_store.audit("demo")
    assert a["total"] == 3
    assert a["fetched_at"] == 999
    assert a["min_ts"] == 100 and a["max_ts"] == 300


def test_read_missing_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(pit_store, "STORE_DIR", tmp_path)
    assert pit_store.read("nope") == []
    assert pit_store.audit("nope")["total"] == 0
