"""Desearch (SN22) adapter — 子网产出的 X/社媒搜索数据。

公开 REST：GET https://api.desearch.ai/twitter（X Search API）。
鉴权：Authorization: <DESEARCH_API_KEY>（原始 key，不加 Bearer）。
计费：$0.15 / 1k posts，单次搜索最低按 10 posts 计费；每页最多 20 条。
本模块按 UTC 日抓取关键词帖子，聚合成日度因子（帖子数 / 平均互动 / 蓝标占比），
源时间戳 = 当日 UTC 零点，provenance = subnet_output（SN22 的索引商品）。
"""
import datetime as dt
import os
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import requests

from contract import SignalRecord

BASE = "https://api.desearch.ai"
SOURCE = "desearch_sn22"
NETUID = 22


def _get_key() -> str | None:
    """DESEARCH_API_KEY 优先取环境变量，其次读项目根目录 .env（gitignore）。"""
    key = os.environ.get("DESEARCH_API_KEY")
    if key:
        return key.strip()
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("DESEARCH_API_KEY="):
                return line.split("=", 1)[1].strip()
    return None


def has_key() -> bool:
    return bool(_get_key())


def _parse_created_at(s: str) -> int:
    """解析 X 的 created_at：'Wed Dec 23 08:17:53 +0000 2026' → Unix 秒。"""
    fmt = "%a %b %d %H:%M:%S %z %Y"
    return int(dt.datetime.strptime(s, fmt).astimezone(dt.timezone.utc).timestamp())


def _int(v: Any) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _engagement(p: dict[str, Any]) -> int:
    keys = ("like_count", "retweet_count", "reply_count", "quote_count", "bookmark_count")
    return sum(_int(p.get(k)) for k in keys)


def search_x(query: str, start_date: str, end_date: str, api_key: str | None = None,
             sort: str = "Top", max_pages: int = 3, timeout: int = 60) -> tuple[list[dict], float]:
    """抓取一个日期窗口的 X 帖子（自动翻页），返回 (posts, cost_usd)。

    单页 5xx 重试 3 次；仍失败时保留已拿到的页并停止翻页（不抛异常）。
    """
    key = api_key or _get_key()
    if not key:
        raise RuntimeError("DESEARCH_API_KEY not set in environment")
    headers = {"Authorization": key, "User-Agent": "bittensor-alt-signals/0.1"}
    params: dict[str, Any] = {"query": query, "start_date": start_date,
                              "end_date": end_date, "sort": sort}
    posts: list[dict] = []
    seen: set[str] = set()
    cost = 0.0
    cursor = None
    for page in range(max_pages):
        if cursor:
            params["cursor"] = cursor
        r = None
        for attempt in range(3):
            try:
                r = requests.get(f"{BASE}/twitter", headers=headers, params=params,
                                 timeout=timeout)
            except requests.RequestException:
                time.sleep(2 ** attempt)
                r = None
                continue
            if r.status_code == 401:
                raise RuntimeError("Desearch 401: DESEARCH_API_KEY 无效")
            if r.status_code == 422:
                raise ValueError("Desearch 422: query 或参数无效（未计费）")
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(float(r.headers.get("Retry-After") or (2 ** attempt)))
                r = None
                continue
            break
        if r is None:
            # 已拿到的页保留；没有拿到任何页才报错
            if not posts:
                raise RuntimeError("Desearch X Search 暂时不可用（5xx/429）")
            break
        cost += float(r.headers.get("X-Desearch-Cost-Usd") or 0.0)
        data = r.json()
        if isinstance(data, dict):
            data = data.get("results") or data.get("posts") or []
        for p in data or []:
            pid = str(p.get("id"))
            if pid in seen:
                continue
            seen.add(pid)
            posts.append(p)
        cursor = r.headers.get("x-desearch-next-cursor")
        if not cursor:
            break
        time.sleep(0.3)
    return posts, round(cost, 6)


def daily_factors(posts: list[dict], query: str, day: dt.date,
                  pages: int = 1) -> list[SignalRecord]:
    """把一天内的帖子聚合成日度因子记录（UTC 零点时间戳）。"""
    ts = int(dt.datetime(day.year, day.month, day.day,
                         tzinfo=dt.timezone.utc).timestamp())
    day_posts = [p for p in posts if _in_day(p, day)]
    n = len(day_posts)
    eng = [_engagement(p) for p in day_posts]
    verified = [p for p in day_posts
                if bool((p.get("user") or {}).get("is_blue_verified"))]
    detail = {"query": query, "posts": n, "pages": pages,
              "note": "per-UTC-day sample, capped by pagination"}
    out = [
        SignalRecord(ts, NETUID, "x_posts", float(n), "subnet_output", SOURCE, detail),
        SignalRecord(ts, NETUID, "x_avg_engagement",
                     (sum(eng) / n) if n else 0.0, "subnet_output", SOURCE, detail),
        SignalRecord(ts, NETUID, "x_verified_share",
                     (len(verified) / n) if n else 0.0, "subnet_output", SOURCE, detail),
    ]
    return out


def _in_day(p: dict, day: dt.date) -> bool:
    s = p.get("created_at")
    if not s:
        return False
    try:
        t = _parse_created_at(s)
    except ValueError:
        return False
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).date() == day


def fetch_factors(query: str = "bittensor OR $TAO", days: int = 14,
                  end_date: dt.date | None = None,
                  api_key: str | None = None, sort: str = "Top",
                  max_pages: int = 3) -> tuple[list[SignalRecord], dict]:
    """逐日抓取最近 days 天并聚合，返回 (records, stats)。

    单日失败跳过并计入 failed_days，不中断其余日期。
    """
    key = api_key or _get_key()
    if not key:
        raise RuntimeError("DESEARCH_API_KEY not set in environment")
    end = end_date or dt.date.today()
    start = end - dt.timedelta(days=days - 1)
    records: list[SignalRecord] = []
    total_posts, total_cost, failed = 0, 0.0, []
    for i in range(days):
        day = start + dt.timedelta(days=i)
        ds = day.isoformat()
        try:
            posts, cost = search_x(query, ds, ds, api_key=key, sort=sort,
                                   max_pages=max_pages)
        except Exception as exc:
            failed.append({"day": ds, "error": str(exc)[:120]})
            continue
        total_posts += len(posts)
        total_cost += cost
        records.extend(daily_factors(posts, query, day))
        time.sleep(0.5)
    stats = {"query": query, "days": days, "days_ok": days - len(failed),
             "posts": total_posts, "cost_usd": round(total_cost, 6),
             "failed_days": failed}
    return records, stats


if __name__ == "__main__":
    import argparse, json
    from pit_store import write, audit
    p = argparse.ArgumentParser()
    p.add_argument("--query", default="bittensor OR $TAO")
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--max-pages", type=int, default=2)
    p.add_argument("--out", default="desearch_22")
    a = p.parse_args()
    recs, stats = fetch_factors(a.query, a.days, max_pages=a.max_pages)
    path = write(recs, a.out)
    print(json.dumps(stats, ensure_ascii=False))
    print(f"wrote {path}  audit={json.dumps(audit(a.out), ensure_ascii=False)}")
