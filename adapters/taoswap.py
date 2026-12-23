"""Taoswap adapter — 免费链上经济数据（alpha 价格/emission/metagraph/区块时间）。

所有时间统一为 Unix 秒；429/5xx 按 Retry-After 退避重试。
"""
import time
from typing import Any

import requests

from contract import SignalRecord, parse_ts

BASE = "https://api.taoswap.org"
RETRY_STATUS = {429, 500, 502, 503, 504}
BLOCK_TS: dict[int, int] = {}


def _get(path: str, **params: Any) -> dict[str, Any]:
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            r = requests.get(f"{BASE}{path}", params=params, timeout=30)
            if r.status_code in RETRY_STATUS:
                wait = float(r.headers.get("Retry-After") or (2 ** (attempt + 1)))
                time.sleep(min(wait, 30.0))
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as exc:
            last_exc = exc
            time.sleep(2 ** attempt)
    raise RuntimeError(f"Taoswap request failed: {path}") from last_exc


def alpha_ohlcv(netuid: int, days: int = 30) -> list[dict[str, Any]]:
    """日频 alpha OHLCV，time 为 Unix 秒（源时间戳，PIT 友好）。"""
    return _get("/subnet-price-history/", netuid=netuid, resolution="D", limit=days)["results"]


def daily_history(netuid: int, days: int = 30) -> list[dict[str, Any]]:
    """子网日频经济快照：emission、矿工数、池子存量等。"""
    return _get(f"/v2/subnets/{netuid}/history/", days=days)["results"]


def metagraph(netuid: int) -> dict[str, Any]:
    """完整 metagraph：256 个 neuron 的 stake/incentive/emission/vtrust。"""
    return _get(f"/metagraph/{netuid}/")


def subnets(limit: int = 300) -> list[dict[str, Any]]:
    """子网列表（含 24h 成交量等字段），用于构造横截面 universe。"""
    return _get("/v2/subnets/", limit=limit)["results"]


def block_timestamp(block: int) -> int:
    """把区块高度映射为 Unix 秒（PIT 时间轴），进程内缓存。"""
    if block not in BLOCK_TS:
        row = _get(f"/blocks/{block}/")
        BLOCK_TS[block] = parse_ts(row.get("timestamp"))
    return BLOCK_TS[block]


def to_records(netuid: int, days: int = 30) -> list[SignalRecord]:
    """把 alpha 收盘价与 emission 转成统一因子记录。"""
    out: list[SignalRecord] = []
    for row in alpha_ohlcv(netuid, days):
        ts = int(row["time"])
        out.append(SignalRecord(ts, netuid, "alpha_close", float(row["close"]),
                                "chain_data", "taoswap", {"volume": row["volume"]}))
    for row in daily_history(netuid, days):
        ts = parse_ts(row.get("date"))
        for key in ("active_miners", "tao_in_pool", "alpha_in_pool", "moving_price",
                    "emission_value", "adr", "top10_share", "holders_count"):
            if key in row and row[key] is not None:
                out.append(SignalRecord(ts, netuid, key, float(row[key]),
                                        "chain_data", "taoswap"))
    return out


if __name__ == "__main__":
    import argparse, json
    p = argparse.ArgumentParser()
    p.add_argument("--netuid", type=int, default=13)
    p.add_argument("--days", type=int, default=7)
    a = p.parse_args()
    recs = to_records(a.netuid, a.days)
    print(json.dumps([r.to_dict() for r in recs[:5]], ensure_ascii=False, indent=2))
    print(f"... {len(recs)} records total")
