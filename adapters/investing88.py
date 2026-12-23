"""Investing88 (SN88) adapter — 子网产出的去中心化 AUM 基金净值数据。

公开 API（无需 key）：
  GET https://api.investing88.ai/pnl  — 全资产净值序列（double-encoded JSON 数组）
    列（Investing/core/db/pnl.col）：
    uid,hotkey,date,asset,block_open,block_high,block_low,block_close,
    value_open,value_high,value_low,value_close,swap_open,swap_high,swap_low,swap_close
  GET /days, /dist — 活跃天数与去重分布（本模块未用）

因子：按 UTC 日聚合矿工净值序列 —— 各资产类别的中位日收益 / 正收益占比（breadth）/
价值加权收益、横截面收益分散度、参与矿工数。
时间戳 = UTC 零点（与 taoswap alpha_close 日线对齐）；provenance = subnet_output。
"""
import datetime as dt
import json
import time
from collections import defaultdict
from typing import Any

import numpy as np
import requests

from contract import SignalRecord, parse_ts

BASE = "https://api.investing88.ai"
SOURCE = "investing88_sn88"
NETUID = 88
COLS = ["uid", "hotkey", "date", "asset",
        "block_open", "block_high", "block_low", "block_close",
        "value_open", "value_high", "value_low", "value_close",
        "swap_open", "swap_high", "swap_low", "swap_close"]


def _get_json(path: str, timeout: int = 60):
    """GET + 重试；API 返回 double-encoded JSON（字符串里套数组），在此解开。"""
    last: Exception | None = None
    for attempt in range(3):
        try:
            r = requests.get(f"{BASE}{path}", timeout=timeout)
            r.raise_for_status()
            data = r.json()
            if isinstance(data, str):
                data = json.loads(data)
            return data
        except Exception as exc:  # noqa: BLE001 - 网络/解析错误统一重试
            last = exc
            time.sleep(2 ** attempt)
    raise RuntimeError(f"Investing88 request failed: {path}") from last


def fetch_pnl() -> list[dict[str, Any]]:
    """拉取 /pnl 并转成 dict 列表（date 保持 ISO 字符串，数值转 float）。"""
    raw = _get_json("/pnl")
    out: list[dict[str, Any]] = []
    for r in raw or []:
        if not isinstance(r, list) or len(r) < 16:
            continue
        d = dict(zip(COLS, r))
        d["uid"] = int(d["uid"])
        d["asset"] = int(d["asset"])
        for k in ("value_open", "value_high", "value_low", "value_close",
                  "swap_open", "swap_high", "swap_low", "swap_close"):
            try:
                d[k] = float(d[k])
            except (TypeError, ValueError):
                d[k] = None
        out.append(d)
    return out


def _zero_day(day_str: str) -> int:
    return parse_ts(day_str)


def daily_factors(rows: list[dict[str, Any]]) -> list[SignalRecord]:
    """按 UTC 日聚合矿工净值变化，生成 SN88 子网因子记录。"""
    by_date: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r.get("date"):
            by_date[str(r["date"])].append(r)

    prev_close: dict[tuple[int, int], float] = {}
    out: list[SignalRecord] = []

    for day in sorted(by_date):
        ts = _zero_day(day)
        if not ts:
            continue
        rets_by_asset: dict[int, list[float]] = defaultdict(list)
        for r in by_date[day]:
            key = (r["uid"], r["asset"])
            v = r.get("value_close")
            prev = prev_close.get(key)
            if v is not None and prev and prev > 0:
                rets_by_asset[r["asset"]].append(v / prev - 1.0)
            if v is not None:
                prev_close[key] = v

        all_rets = [x for xs in rets_by_asset.values() for x in xs]
        detail = {"n_miners": len(by_date[day]), "assets": sorted(rets_by_asset)}

        for asset in sorted(rets_by_asset):
            rets = rets_by_asset[asset]
            if len(rets) < 2:
                continue
            arr = np.array(rets)
            out.append(SignalRecord(
                ts, NETUID, f"inv_ret_med_a{asset}", float(np.median(arr)),
                "subnet_output", SOURCE, detail))
            out.append(SignalRecord(
                ts, NETUID, f"inv_breadth_a{asset}", float((arr > 0).mean()),
                "subnet_output", SOURCE, detail))
            out.append(SignalRecord(
                ts, NETUID, f"inv_ret_mean_a{asset}", float(arr.mean()),
                "subnet_output", SOURCE, detail))

        if len(all_rets) >= 2:
            arr = np.array(all_rets)
            out.append(SignalRecord(
                ts, NETUID, "inv_ret_disp", float(arr.std()),
                "subnet_output", SOURCE, detail))
        out.append(SignalRecord(
            ts, NETUID, "inv_miners", float(len(by_date[day])),
            "subnet_output", SOURCE, detail))
    return out


def fetch_factors() -> list[SignalRecord]:
    rows = fetch_pnl()
    if not rows:
        return []
    return daily_factors(rows)


if __name__ == "__main__":
    import argparse
    from pit_store import write, audit
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="investing_88")
    a = p.parse_args()
    recs = fetch_factors()
    path = write(recs, a.out)
    print(f"wrote {len(recs)} records -> {path}")
    print(json.dumps(audit(a.out), ensure_ascii=False))
