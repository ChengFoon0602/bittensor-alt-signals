"""端到端 Demo：拉取 → PIT 落盘 → 因子化 → 抗同质化评分 → WF 回测 → Dashboard。

一键跑通从零到出图。SN13 端点 464 期间自动跳过社媒信号；恢复后设置 MC_API 即可纳入。
用法：PYTHONPATH=. python demo.py --netuid 13 --days 60
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from adapters import taoswap
from pit_store import write, read, audit
from validation.diversity import score
from validation.walkforward import prepare_dataset, run
from dashboard.build import build_html


def build_daily_returns(rows: list[dict], netuid: int) -> dict[int, float]:
    """用 alpha 收盘价算次日收益，作为因子验证的 target（链上资产，不含未来）。"""
    closes = {int(r["time"]): float(r["close"]) for r in taoswap.alpha_ohlcv(netuid, 120)}
    ts = sorted(closes)
    return {t: closes.get(t + 86400, closes[t]) / closes[t] - 1 for t in ts}


def main(netuid: int, days: int) -> None:
    recs = taoswap.to_records(netuid, days)
    path = write(recs, f"taoswap_{netuid}")
    print(f"[1/4] PIT 落盘: {path}  audit={json.dumps(audit(f'taoswap_{netuid}'), ensure_ascii=False)}")

    # 按 factor_name 分组，timestamp 对齐
    grouped: dict[str, list] = defaultdict(list)
    for r in read(f"taoswap_{netuid}"):
        grouped[r.factor_name].append(r)

    target = build_daily_returns([], netuid)
    report = score(dict(grouped), target, rho_cut=0.9)
    print(f"[2/4] 抗同质化评分: selected={report['selected']}")
    for name, d in report["details"].items():
        print(f"      {name:16s} IC={d['residual_ic']:+.3f} rho_max={d['rho_max']:.3f} "
              f"{'PASS' if d['selected'] else 'FAIL'}")

    try:
        from adapters import sn13
        import datetime as dt
        end = dt.date.today().isoformat()
        start = (dt.date.today() - dt.timedelta(days=3)).isoformat()
        social = sn13.to_records(sn13.query(["bitcoin"], start, end, limit=50))
        if social:
            write(social, "sn13_social")
            print(f"[3/4] SN13 社媒记录: {len(social)} 条")
        else:
            print("[3/4] SN13 不可用（464），跳过；链上因子链完整")
    except Exception as e:
        print(f"[3/4] SN13 跳过: {e}")

    print(f"[3/4] WF 回测 + Dashboard:")
    factors, target, ts = prepare_dataset(netuid, days)
    result = run(factors, target, ts)
    m = result["metrics"]
    print(f"      策略 {m['strategy']['total_return']:+.2%} vs 基线 {m['baseline']['total_return']:+.2%} "
          f"({len(result['test_dates'])} 测试日, {m['trades']} 次换仓, {m['cost_bps']}bps)")
    out = Path("dashboard/report.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_html(result, netuid), encoding="utf-8")
    print(f"      Dashboard: {out.resolve()}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--netuid", type=int, default=13)
    p.add_argument("--days", type=int, default=30)
    a = p.parse_args()
    main(a.netuid, a.days)
