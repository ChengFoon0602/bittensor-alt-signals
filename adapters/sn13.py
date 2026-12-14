"""SN13 Macrocosmos adapter — 真子网产出（X/Reddit 社媒）。

HTTP 464 = SN13 矿工网络临时不可用，官方列为可重试错误（同 503/504）；
401 才是 key 无效。本 adapter 带指数退避，464 时不阻塞退出。
"""
import os
import time
from typing import Any

import requests

from contract import SignalRecord

URL = "https://constellation.api.cloud.macrocosmos.ai/sn13.v1.Sn13Service/OnDemandData"


def query(keywords: list[str], start: str, end: str, source: str = "X",
          limit: int = 10, max_retries: int = 3) -> dict[str, Any] | None:
    api_key = os.environ.get("MC_API")
    if not api_key:
        raise RuntimeError("MC_API not set in environment")
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = {"source": source, "keywords": keywords, "start_date": start,
            "end_date": end, "limit": limit, "keyword_mode": "any"}
    for attempt in range(max_retries + 1):
        try:
            r = requests.post(URL, headers=headers, json=body, timeout=70)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (464, 503, 504):
                wait = 2 ** attempt
                print(f"SN13 HTTP {r.status_code}, retry in {wait}s "
                      f"({attempt + 1}/{max_retries})")
                if attempt < max_retries:
                    time.sleep(wait)
                    continue
                print("SN13 unavailable after retries; skipping (chain sources unaffected)")
                return None
            r.raise_for_status()
        except requests.RequestException as e:
            print(f"SN13 request error: {e}")
            if attempt < max_retries:
                time.sleep(2 ** attempt)
                continue
    return None


def to_records(response: dict[str, Any] | None, factor: str = "social_volume") -> list[SignalRecord]:
    if not response:
        return []
    posts = response.get("data", response.get("results", response))
    if isinstance(posts, dict):
        posts = posts.get("posts", [])
    out = []
    for p in posts:
        ts = p.get("timestamp") or p.get("datetime")
        if not ts:
            continue
        out.append(SignalRecord(int(ts), None, factor, 1.0, "subnet_output",
                                "macrocosmos_sn13", {"uri": p.get("uri")}))
    return out


if __name__ == "__main__":
    import argparse, json, datetime as dt
    p = argparse.ArgumentParser()
    p.add_argument("--keywords", nargs="+", default=["bitcoin"])
    p.add_argument("--limit", type=int, default=5)
    a = p.parse_args()
    end = dt.date.today().isoformat()
    start = (dt.date.today() - dt.timedelta(days=3)).isoformat()
    data = query(a.keywords, start, end, limit=a.limit)
    recs = to_records(data)
    print(json.dumps([r.to_dict() for r in recs[:5]], ensure_ascii=False, indent=2))
    print(f"... {len(recs)} records total")
