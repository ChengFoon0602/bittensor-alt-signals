"""Bittensor RPC adapter — 链上治理数据（metagraph 质押/权重）。

公共端点无需 key；若未安装 bittensor SDK，退化为 HTTP 探测，
因子化直接消费 Taoswap metagraph（同一链上数据的 REST 镜像）。

PIT 时间轴：metagraph 的 last_update 是 tempo 内偏移，不是绝对时间；
updated_at_block 是区块高度，也不是 Unix 秒。两者都不能直接当信号时间戳。
这里用 block→timestamp 映射（传入 block_times，或调 Taoswap /blocks/{block}/）
统一到 Unix 秒；映射不可得时跳过该 neuron，绝不把区块高度伪装成时间。
"""
from typing import Any

from contract import SignalRecord

# 公共 RPC（WebSocket，需要 bittensor SDK 才能解析）
ENDPOINTS = {
    "finney": "wss://entrypoint-finney.opentensor.ai:443",
    "lite": "wss://lite.chain.opentensor.ai:443",
    "archive": "wss://archive.chain.opentensor.ai:443",
}


def metagraph_via_sdk(netuid: int) -> Any:
    import bittensor as bt
    sub = bt.Subtensor(network="finney")
    return sub.metagraph(netuid=netuid)


def to_records(neurons: list[dict[str, Any]], netuid: int,
               block_times: dict[int, int] | None = None) -> list[SignalRecord]:
    """把 metagraph neurons 转成质押/激励/信任因子，provenance = chain_data。

    时间戳 = updated_at_block 的区块时间（Unix 秒），detail 里保留区块高度。
    """
    from adapters import taoswap

    resolved: dict[int, int] = dict(block_times or {})
    blocks = []
    for n in neurons:
        b = n.get("updated_at_block") or n.get("last_update_block")
        if b:
            blocks.append(int(b))
    for b in set(blocks):
        if b in resolved:
            continue
        try:
            resolved[b] = taoswap.block_timestamp(b)
        except Exception:
            pass

    out = []
    for n in neurons:
        b = n.get("updated_at_block") or n.get("last_update_block")
        ts = resolved.get(int(b)) if b else None
        if not ts:
            continue
        detail = {"uid": n.get("uid"), "block": int(b)}
        out.append(SignalRecord(ts, netuid, "stake", float(n["stake"]),
                                "chain_data", "bittensor_rpc", detail))
        out.append(SignalRecord(ts, netuid, "incentive", float(n["incentive"]),
                                "chain_data", "bittensor_rpc", detail))
        out.append(SignalRecord(ts, netuid, "vtrust", float(n["vtrust"]),
                                "chain_data", "bittensor_rpc", detail))
    return out


if __name__ == "__main__":
    import argparse, json
    from adapters.taoswap import metagraph
    p = argparse.ArgumentParser()
    p.add_argument("--netuid", type=int, default=13)
    a = p.parse_args()
    mg = metagraph(a.netuid)  # 同链数据的 REST 镜像，SDK 不可用时的等价路径
    recs = to_records(mg["neurons"], a.netuid)
    print(json.dumps([r.to_dict() for r in recs[:5]], ensure_ascii=False, indent=2))
    print(f"... {len(recs)} records total")
