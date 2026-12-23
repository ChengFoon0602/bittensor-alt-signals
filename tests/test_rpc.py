from adapters.rpc import to_records


def _neuron():
    return {"uid": 0, "stake": 1.0, "incentive": 0.5, "vtrust": 0.0,
            "updated_at_block": 9721176, "last_update_block": 9714072}


def test_rpc_block_to_unix_timestamp():
    recs = to_records([_neuron()], 13, block_times={9721176: 1797000000})
    assert len(recs) == 3
    assert all(r.timestamp == 1797000000 for r in recs)
    assert recs[0].detail["block"] == 9721176


def test_rpc_skips_when_block_time_unavailable(monkeypatch):
    import adapters.taoswap as taoswap

    def boom(_):
        raise RuntimeError("offline")

    monkeypatch.setattr(taoswap, "block_timestamp", boom)
    assert to_records([_neuron()], 13) == []
