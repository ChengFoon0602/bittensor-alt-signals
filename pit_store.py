"""PIT 落盘层：因子记录按源时间戳落盘，禁止回看未来。

- 每条记录带源时间戳（Unix 秒）与 provenance；
- 写入时记录 fetched_at（本次抓取时间）到 .meta.json 侧车，便于审计；
- 读取时 as_of 截断：只返回 timestamp <= as_of 的记录。
"""
import json
import os
import time
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from contract import SignalRecord

STORE_DIR = Path(__file__).parent / "data" / "factors"


def _path(name: str) -> Path:
    return STORE_DIR / f"{name}.jsonl"


def write(records: Iterable[SignalRecord], name: str, fetched_at: int | None = None) -> Path:
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    path = _path(name)
    rows = sorted(records, key=lambda x: (x.timestamp, x.factor_name))
    tmp = path.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
    os.replace(tmp, path)
    meta = {
        "name": name,
        "fetched_at": int(fetched_at if fetched_at is not None else time.time()),
        "count": len(rows),
        "min_ts": min((r.timestamp for r in rows), default=None),
        "max_ts": max((r.timestamp for r in rows), default=None),
    }
    (STORE_DIR / f"{name}.meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def read(name: str, as_of: int | None = None) -> list[SignalRecord]:
    """as_of 截断：只能读到该时间戳及以前的数据，杜绝前瞻。"""
    path = _path(name)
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
    meta = {}
    meta_path = STORE_DIR / f"{name}.meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    return {"total": len(recs), "by_provenance": dict(by_source),
            "min_ts": min((r.timestamp for r in recs), default=None),
            "max_ts": max((r.timestamp for r in recs), default=None),
            "fetched_at": meta.get("fetched_at")}
