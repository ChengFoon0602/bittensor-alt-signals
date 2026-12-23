"""端到端 Demo：拉取 → PIT 快照落盘 → 抗同质化选择 → WF 回测 → Dashboard。

一键跑通从零到出图。SN13 端点 464 期间自动跳过社媒信号；恢复后设置 MC_API 即可纳入。
Desearch SN22（X 搜索）在有 DESEARCH_API_KEY 时自动纳入；无 key 时跳过。
Investing88 SN88（去中心化 AUM 基金净值）公开 API，无需 key，自动纳入。
用法：python demo.py --netuid 13 --days 60
离线：python demo.py --netuid 13 --offline   # 只读 data/factors 中已有快照
"""
import argparse
import json
from pathlib import Path

from adapters import taoswap
from pit_store import write, read, audit
from validation.walkforward import prepare_dataset, run
from dashboard.build import build_html


def build_daily_returns(records) -> dict[int, float]:
    """用 PIT store 中的 alpha 收盘价算次日收益，作为因子验证的 target。"""
    closes = {r.timestamp: r.value for r in records if r.factor_name == "alpha_close"}
    ts = sorted(closes)
    return {ts[i]: closes[ts[i + 1]] / closes[ts[i]] - 1.0 for i in range(len(ts) - 1)}


def main(netuid: int, days: int, offline: bool = False, topk: int = 1,
         x_query: str = "bittensor OR $TAO", x_days: int = 14, x_pages: int = 3,
         skip_x: bool = False, skip_inv: bool = False) -> None:
    name = f"taoswap_{netuid}"
    if offline:
        recs = read(name)
        if not recs:
            raise SystemExit(
                f"PIT store 为空: {name}；先在线运行一次或检查 data/factors/")
        print(f"[1/6] 离线读取 PIT 快照: {name}  audit={json.dumps(audit(name), ensure_ascii=False)}")
    else:
        recs = taoswap.to_records(netuid, days)
        path = write(recs, name)
        print(f"[1/6] PIT 落盘: {path}  audit={json.dumps(audit(name), ensure_ascii=False)}")
        recs = read(name)

    target = build_daily_returns(recs)
    print(f"[2/6] 样本: {len(recs)} 条记录 / {len(target)} 个日度收益")

    if offline:
        print("[3/6] 离线模式：跳过 SN13 网络请求")
    else:
        try:
            from adapters import sn13
            import datetime as dt
            end = dt.date.today().isoformat()
            start = (dt.date.today() - dt.timedelta(days=3)).isoformat()
            social = sn13.to_records(sn13.query(["bitcoin"], start, end, limit=50))
            if social:
                write(social, "sn13_social")
                print(f"[3/6] SN13 社媒记录: {len(social)} 条")
            else:
                print("[3/6] SN13 不可用（464），跳过；链上因子链完整")
        except Exception as e:
            print(f"[3/6] SN13 跳过: {e}")

    # Desearch SN22：无 key / 离线时跳过；有 key 时按 UTC 日抓取 X 帖子并聚合
    if skip_x:
        print("[4/6] Desearch SN22：按 --skip-x 跳过")
    elif offline:
        if read("desearch_22"):
            print(f"[4/6] Desearch SN22 离线快照: audit={json.dumps(audit('desearch_22'), ensure_ascii=False)}")
        else:
            print("[4/6] Desearch SN22 离线模式：无快照，跳过")
    else:
        try:
            from adapters import desearch
            if not desearch.has_key():
                print("[4/6] Desearch SN22 跳过: DESEARCH_API_KEY not set")
            else:
                x_recs, x_stats = desearch.fetch_factors(
                    query=x_query, days=x_days, max_pages=x_pages)
                x_path = write(x_recs, "desearch_22")
                print(f"[4/6] Desearch SN22 社媒: {x_stats} -> {x_path}")
        except Exception as e:
            print(f"[4/6] Desearch SN22 跳过: {e}")

    # Investing88 SN88：去中心化 AUM 基金净值序列 → 横截面收益/breadth/分散度因子
    if skip_inv:
        print("[5/6] Investing88 SN88：按 --skip-inv 跳过")
    elif offline:
        if read("investing_88"):
            print(f"[5/6] Investing88 SN88 离线快照: audit={json.dumps(audit('investing_88'), ensure_ascii=False)}")
        else:
            print("[5/6] Investing88 SN88 离线模式：无快照，跳过")
    else:
        try:
            from adapters import investing88
            inv_recs = investing88.fetch_factors()
            if inv_recs:
                inv_path = write(inv_recs, "investing_88")
                print(f"[5/6] Investing88 SN88 基金净值因子: {len(inv_recs)} 条 -> {inv_path}")
            else:
                print("[5/6] Investing88 SN88：接口返回空")
        except Exception as e:
            print(f"[5/6] Investing88 SN88 跳过: {e}")

    factors, wf_target, ts = prepare_dataset(netuid, days)
    result = run(factors, wf_target, ts, topk=topk)
    m = result["metrics"]
    sel = result.get("selection_counts", {})
    if sel:
        summary = ", ".join(f"{k}={v}d" for k, v in
                            sorted(sel.items(), key=lambda kv: -kv[1]))
        print(f"[6/6] WF 抗同质化选择（逐日 train-only）: {summary}")
    print("[6/6] WF 回测 + Dashboard:")
    print(f"      策略 {m['strategy']['total_return']:+.2%} vs 基线 {m['baseline']['total_return']:+.2%} "
          f"({len(result['test_dates'])} 测试日, {m['trades']} 次换仓, {m['cost_bps']}bps)")
    sig = result.get("significance", {})
    if sig:
        print(f"      显著性（策略日收益符号翻转置换）: mean={sig['mean_daily']:+.4%} "
              f"t={sig['t_stat']:+.2f} p={sig['p_value']:.3f} n={sig['n']}")
    out = Path(__file__).resolve().parent / "dashboard" / "report.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_html(result, netuid), encoding="utf-8")
    print(f"      Dashboard: {out}")


def cli(argv=None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--netuid", type=int, default=13)
    p.add_argument("--days", type=int, default=60)
    p.add_argument("--offline", action="store_true",
                   help="只读 data/factors 快照，不发网络请求")
    p.add_argument("--topk", type=int, default=1, help="每日选入的独立因子数")
    p.add_argument("--x-query", default="bittensor OR $TAO", help="Desearch X 搜索 query")
    p.add_argument("--x-days", type=int, default=14, help="Desearch 抓取最近多少天")
    p.add_argument("--x-pages", type=int, default=3, help="Desearch 每日最多翻页数（20 条/页）")
    p.add_argument("--skip-x", action="store_true", help="跳过 Desearch SN22 抓取")
    p.add_argument("--skip-inv", action="store_true", help="跳过 Investing88 SN88 抓取")
    t = p.parse_args(argv)
    main(t.netuid, t.days, offline=t.offline, topk=t.topk,
         x_query=t.x_query, x_days=t.x_days, x_pages=t.x_pages, skip_x=t.skip_x,
         skip_inv=t.skip_inv)


if __name__ == "__main__":
    cli()
