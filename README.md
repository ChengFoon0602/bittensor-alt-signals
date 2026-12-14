# Bittensor 另类信号 — Checkpoint #2 原型

Track 3 参赛项目：用 Bittensor 子网/链上数据做另类信号源，用严格的 PIT / walk-forward 框架做验证。所有外部数据落盘时保留源时间戳与 provenance，不回看未来。

## 数据源状态（2026-12-14 实测）

| 源 | 性质 | 状态 | 备注 |
|---|---|---|---|
| SN13 Macrocosmos OnDemand | 真子网产出（X/Reddit 社媒） | 464 持续（SN13 矿工网络临时不可用，官方列为可重试错误） | key 有效则等恢复；401 才是 key 无效 |
| Taoswap | 链上经济数据 | 200 OK | metagraph / alpha OHLCV / emission / weights，全免费无 key |
| Bittensor RPC | 链上治理数据 | 端点可达 | metagraph 质押/权重，free |

## 布局

```
contract.py   # 统一数据契约 SignalRecord + parse_ts（整数或 ISO 日期 → Unix 秒）
adapters/     # 各数据源 adapter，统一输出 SignalRecord
  taoswap.py  # 链上经济数据（OHLCV / daily history / metagraph）
  sn13.py     # Macrocosmos 社媒（464 退避重试，恢复后需 MC_API）
  rpc.py      # Bittensor RPC metagraph（block 序时间轴）
pit_store.py  # 带源时间戳的因子落盘/读取/as-of 截断/审计
demo.py       # 端到端 pipeline：拉取 → PIT 落盘 → 抗同质化评分
validation/
  diversity.py    # 秩相关 IC + 正交化残差 + rho_cut 去重
  walkforward.py  # walk-forward 净值对照（训练只用 t 之前样本 + 双边成本）
dashboard/
  build.py        # 生成自包含 HTML（内嵌 JSON + Canvas，零 CDN）
  report.html     # 实测产物：策略 +2.56% vs 基线 -17.61%（54 测试日）
docs/
  demo-recording-script.md  # 3 分钟录屏分镜
  pitch.html                # 10 页 Pitch deck（自包含，零依赖）
data/factors/       # 落盘 jsonl（gitignore 大文件）
```

## 快速开始

```bash
PYTHONPATH=. python demo.py --netuid 13 --days 60
PYTHONPATH=. python dashboard/build.py --netuid 13 --days 60 --out dashboard/report.html
# 可选：SN13 恢复且提供 key 后，社媒信号会被自动纳入
export MC_API=<your-key>
```

`demo.py` 一条命令跑通全链（拉取 → PIT 落盘 → 抗同质化评分 → SN13 降级 → WF 回测 → Dashboard 生成）。录屏分镜见 `docs/demo-recording-script.md`，10 页 Pitch deck 见 `docs/pitch.html`（浏览器打开，←/→ 或 1–10 翻页）。
```

输出示例（实测 2026-12-14）：落盘 278 条 chain_data、抗同质化评分从 9 个因子里选出
`alpha_in_pool / moving_price / top10_share`（已剔除同源自相关的副本）；SN13 端点 464 期间自动跳过，链上链路不受影响。

## PIT 红线

- 所有信号必须带源时间戳才能进因子库；「用今天的 API 响应填历史日期」是前瞻偏差。
- `last_update` 是 tempo 内偏移，不是绝对时间 → 用 `updated_at_block` 作 block 序时间轴。
- `pit_store.read(name, as_of=T)` 只返回 `timestamp <= T` 的记录，回测严禁越过 as_of。

## 披露

本项目为已有量化研究框架（github.com/ChengFoon0602/quant）的参赛延伸，仅新增代码在此公开仓库，不复制私有仓库内容。
