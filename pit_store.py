"""PIT 落盘层：因子记录按源时间戳落盘，禁止回看未来。"""
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from contract import SignalRecord

STORE_DIR = Path(__file__).parent / "data" / "factors"


def write(records: Iterable[SignalRecord], name: str) -> Path:
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    path = STORE_DIR / f"{name}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for r in sorted(records, key=lambda x: x.timestamp):
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
    return path


def read(name: str, as_of: int | None = None) -> list[SignalRecord]:
    """as_of 截断：只能读到该时间戳及以前的数据，杜绝前瞻。"""
    path = STORE_DIR / f"{name}.jsonl"
    if not path.exists():
        return []
    out = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            r = SignalRecord(**json.loads(line))
            if as_of is None or r.timestamp <= as_of:
                out.append(r)
    return out


def audit(name: str) -> dict:
    recs = read(name)
    by_source: dict[str, int] = defaultdict(int)
    for r in recs:
        by_source[r.provenance] += 1
    return {"total": len(recs), "by_provenance": dict(by_source),
            "min_ts": min((r.timestamp for r in recs), default=None),
            "max_ts": max((r.timestamp for r in recs), default=None)}
