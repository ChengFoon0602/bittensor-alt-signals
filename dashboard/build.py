"""最小可视化：把 walk-forward 结果生成自包含 HTML（内嵌 JSON + Canvas，零外部依赖）。

回测数据来自 pit_store 快照（先跑 demo.py 落盘）。
用法：python dashboard/build.py --out dashboard/report.html
"""
import argparse
import json
from pathlib import Path

from validation.walkforward import prepare_dataset, run


def build_html(result: dict, netuid: int) -> str:
    payload = json.dumps(result, ensure_ascii=False)
    m = result["metrics"]
    st, base = m["strategy"], m["baseline"]
    sel = result.get("selection_counts") or {}
    sel_html = ("<div class=\"sub\">逐日 train-only 选因子: "
                + " · ".join(f"{k} {v}d" for k, v in
                             sorted(sel.items(), key=lambda kv: -kv[1]))
                + "</div>") if sel else ""
    sig = result.get("significance") or {}
    sig_html = ("<div class=\"sub\">显著性（策略日收益符号翻转置换）: "
                f"mean={sig.get('mean_daily', 0):+.4%} · t={sig.get('t_stat', 0):+.2f} · "
                f"p={sig.get('p_value', 1):.3f} · n={sig.get('n', 0)}</div>") if sig else ""
    fi_html = _ic_table(result.get("factor_ic") or {})
    heat_html = _heatmap(result.get("corr") or {})
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>Bittensor Alt-Signal — Walk-Forward Report</title>
<style>
  body {{ background:#0d1117; color:#c9d1d9; font-family:ui-monospace,Consolas,monospace;
         margin:24px auto; max-width:960px }}
  h1 {{ font-size:20px; color:#58a6ff }}
  .sub {{ color:#8b949e; font-size:13px; margin-bottom:20px }}
  table {{ border-collapse:collapse; width:100%; margin:16px 0 }}
  th,td {{ border:1px solid #30363d; padding:8px 12px; text-align:right }}
  th {{ color:#8b949e; font-weight:normal }}
  td:first-child,th:first-child {{ text-align:left }}
  .up {{ color:#3fb950 }} .down {{ color:#f85149 }}
  canvas {{ background:#161b22; border:1px solid #30363d; border-radius:6px }}
  .legend span {{ margin-right:20px; font-size:13px }}
  h2 {{ font-size:15px; color:#58a6ff; margin:22px 0 8px }}
  table.mini td, table.mini th {{ padding:5px 8px; font-size:13px }}
  table.heat {{ table-layout:fixed }}
  table.heat th:first-child {{ width:88px }}
  table.heat td {{ padding:2px 1px; text-align:center; font-size:9px; color:#e6edf3 }}
  table.heat th {{ padding:2px 1px; font-size:9px; text-align:center; overflow-wrap:anywhere }}
</style></head><body>
<h1>Bittensor Alt-Signal · Walk-Forward 净值对照</h1>
<div class="sub">netuid {netuid} · PIT 落盘 · walk-forward · 双边成本 {m['cost_bps']} bps · {len(result['test_dates'])} 个测试日</div>
<table>
<tr><th>指标</th><th>策略</th><th>基线(买入持有)</th></tr>
<tr><td>总收益</td><td class="{'up' if st['total_return']>0 else 'down'}">{st['total_return']:+.2%}</td>
    <td class="{'up' if base['total_return']>0 else 'down'}">{base['total_return']:+.2%}</td></tr>
<tr><td>最大回撤</td><td>{st['max_dd']:.2%}</td><td>{base['max_dd']:.2%}</td></tr>
<tr><td>Sharpe(年化)</td><td>{st['sharpe']:.3f}</td><td>{base['sharpe']:.3f}</td></tr>
</table>
<div class="sub">换仓次数 {m['trades']} · 候选因子 {', '.join(result['config']['factors'])}</div>
{sel_html}
{sig_html}
<div class="legend"><span style="color:#58a6ff">━ 策略</span><span style="color:#8b949e">━ 基线</span></div>
<canvas id="c" width="900" height="320"></canvas>
<script>
const R = {payload};
const c = document.getElementById('c'), ctx = c.getContext('2d');
const S = R.strategy, B = R.baseline, n = S.length;
const all = S.concat(B), lo = Math.min(...all), hi = Math.max(...all);
const pad = 20, W = c.width-pad*2, H = c.height-pad*2;
const X = i => pad + i/(n-1)*W, Y = v => pad + (hi-v)/(hi-lo)*H;
ctx.strokeStyle='#30363d'; ctx.beginPath();
ctx.moveTo(pad,Y(1)); ctx.lineTo(pad+W,Y(1)); ctx.stroke();
function line(arr,color) {{ ctx.strokeStyle=color; ctx.lineWidth=2; ctx.beginPath();
  arr.forEach((v,i)=> i?ctx.lineTo(X(i),Y(v)):ctx.moveTo(X(i),Y(v))); ctx.stroke(); }}
line(B,'#8b949e'); line(S,'#58a6ff');
</script>
<h2>因子 IC（train-only，逐日）</h2>
{fi_html}
<h2>候选因子相关性（样本内描述性）</h2>
{heat_html}
</body></html>"""


def _ic_table(factor_ic: dict) -> str:
    if not factor_ic:
        return "<div class=\"sub\">无数据</div>"
    rows = []
    for f, d in sorted(factor_ic.items(), key=lambda kv: -kv[1]["selected_days"]):
        rows.append(f"<tr><td>{f}</td><td>{d['mean_ic']:+.3f}</td><td>{d['icir']:+.2f}</td>"
                    f"<td>{d['selected_days']}</td><td>{d['n_days']}</td></tr>")
    return ("<table class=\"mini\"><tr><th>因子</th><th>平均 IC</th><th>ICIR</th>"
            "<th>入选天数</th><th>样本天数</th></tr>" + "".join(rows) + "</table>")


def _heatmap(corr: dict) -> str:
    names = corr.get("names") or []
    mat = corr.get("matrix") or []
    if not names or not mat:
        return "<div class=\"sub\">无数据</div>"

    def cell(v: float) -> str:
        a = min(1.0, abs(v))
        color = f"rgba(248,81,73,{a:.2f})" if v > 0 else f"rgba(88,166,255,{a:.2f})"
        return f'<td style="background:{color}" title="{v:+.2f}">{v:+.2f}</td>'

    header = "<tr><th></th>" + "".join(f"<th>{n}</th>" for n in names) + "</tr>"
    rows = []
    for i, n in enumerate(names):
        rows.append(f"<tr><th>{n}</th>"
                    + "".join(cell(mat[i][j]) for j in range(len(names))) + "</tr>")
    return f"<table class=\"heat\">{header}{''.join(rows)}</table>"


def main(netuid: int, days: int, out: str) -> None:
    factors, target, ts = prepare_dataset(netuid, days)
    result = run(factors, target, ts)
    html = build_html(result, netuid)
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")
    m = result["metrics"]
    print(f"report: {p}")
    print(f"strategy {m['strategy']['total_return']:+.2%} vs baseline {m['baseline']['total_return']:+.2%}, "
          f"{len(result['test_dates'])} test days")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--netuid", type=int, default=13)
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--out", default="dashboard/report.html")
    a = ap.parse_args()
    main(a.netuid, a.days, a.out)
