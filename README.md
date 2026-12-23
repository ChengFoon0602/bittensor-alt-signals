# Bittensor 另类信号 — Checkpoint #2 原型

Track 3 参赛项目：用 Bittensor 子网/链上数据做另类信号源，用严格的 PIT / walk-forward 框架做验证。所有外部数据落盘时保留源时间戳与 provenance，不回看未来。

## 数据源状态（2026-12-14 实测）

| 源 | 性质 | 状态 | 备注 |
|---|---|---|---|
| SN13 Macrocosmos OnDemand | 真子网产出（X/Reddit 社媒） | 464 持续（SN13 矿工网络临时不可用，官方列为可重试错误） | key 有效则等恢复；401 才是 key 无效 |
| **SN22 Desearch X Search** | 真子网产出（X/Twitter 搜索索引） | **200 OK（已接入）** | `DESEARCH_API_KEY`（`Authorization: <key>`）；$0.15/1k posts；实测 14 天 501 帖 ≈ $0.079 |
| **SN88 Investing88** | 真子网产出（去中心化 AUM 基金净值） | **200 OK（已接入，无需 key）** | `https://api.investing88.ai/pnl`（double-encoded JSON）；74 天 / 170 miners / asset 0(TAO/Alpha staking)+asset 1(US stocks)；聚合为 6 类 `inv_*` 因子 |
| SN6 Numinous（经 Desearch `/numinous/forecasts`） | 预测市场事件概率 | 503 暂时不可用（2026-12-23 实测） | 接口已确认存在，恢复后可接入 |
| Taoswap | 链上经济数据 | 200 OK | metagraph / alpha OHLCV / emission / weights，全免费无 key |
| Bittensor RPC | 链上治理数据 | 端点可达 | metagraph 质押/权重，free；区块高度经 Taoswap `/blocks/` 映射为 Unix 秒 |

## 布局

```
pyproject.toml  # 包元数据 + 依赖（numpy / requests）+ console script alt-signals
contract.py   # 统一数据契约 SignalRecord + parse_ts（整数或 ISO 日期 → Unix 秒）
adapters/     # 各数据源 adapter，统一输出 SignalRecord
  taoswap.py  # 链上经济数据（OHLCV / daily history / metagraph / block→timestamp）
  sn13.py     # Macrocosmos 社媒（464 退避重试，恢复后需 MC_API）
  desearch.py # Desearch SN22 X 搜索（按 UTC 日翻页聚合：x_posts / x_avg_engagement / x_verified_share）
  investing88.py # Investing88 SN88 基金净值（按 UTC 日聚合：inv_ret_med/breadth/mean/dispersion/miners）
  rpc.py      # Bittensor RPC metagraph（block 高度→Unix 秒，附 block 高度）
pit_store.py  # 带源时间戳的因子落盘/读取/as-of 截断/审计（含 fetched_at 侧车）
demo.py       # 端到端 pipeline：拉取 → PIT 落盘 → WF 抗同质化选择 → Dashboard
validation/
  diversity.py    # 秩相关 IC + 正交化残差 + rho_cut 去重（全样本工具，带 as_of 参数）
  walkforward.py  # walk-forward 净值对照（训练只用 t 之前样本 + 逐日 train-only 选因子 + 双边成本）
  stats.py        # 符号翻转置换检验（策略日收益 t-stat / p-value）
  cross_section.py # 多 netuid 横截面 IC（Spearman rank IC / ICIR / t / 置换 p）
dashboard/
  build.py        # 生成自包含 HTML（净值曲线 + 因子 IC 表 + 相关性热图，零 CDN）
  report.html     # 实测产物
docs/
  demo-recording-script.md  # 3 分钟录屏分镜
  pitch.html                # 10 页 Pitch deck（自包含，零依赖）
data/factors/       # 落盘 jsonl + .meta.json（gitignore 大文件）
tests/              # pytest：PIT 截断 / 因果性 / 抗同质化 / RPC 时间轴
.github/workflows/  # CI：pytest
```

## 快速开始

```bash
pip install -e .            # 进入项目根目录后执行（或直接 PYTHONPATH=. 运行）
alt-signals demo --netuid 13 --days 60     # 在线拉取 + 落盘 + 回测 + 生成 dashboard
alt-signals demo --netuid 13 --offline     # 离线：只读 data/factors 中已有快照
# 可选：SN13 恢复且提供 key 后，社媒信号会被自动纳入
export MC_API=<your-key>
# 可选：Desearch SN22 X 搜索（也可写入项目根目录 .env，已被 gitignore）
export DESEARCH_API_KEY=<your-key>
```

`demo.py` 第 4 步在有 `DESEARCH_API_KEY` 时抓取最近 14 天 X 帖子（`--x-query` / `--x-days` / `--x-pages` 可调），聚合为 3 个 SN22 因子写入 `data/factors/desearch_22.jsonl`；第 5 步从 Investing88 SN88 公开 API 拉取全资产净值序列并聚合为 `inv_*` 因子写入 `data/factors/investing_88.jsonl`（无需 key，可用 `--skip-inv` 跳过）。两者都按时间戳并入 walk-forward 候选池；无 key / 接口不可用时自动跳过，不影响其他链路。

也可以不安装：
```bash
PYTHONPATH=. python demo.py --netuid 13 --days 60
PYTHONPATH=. python demo.py --netuid 13 --days 60 --offline
```

回测只读 `pit_store` 中落盘的快照，不再触发网络请求；`data/factors/*.meta.json` 记录 `fetched_at` 供审计。录屏分镜见 `docs/demo-recording-script.md`，10 页 Pitch deck 见 `docs/pitch.html`（浏览器打开，←/→ 或 1–10 翻页）。

测试：
```bash
python -m pytest -q
```

多 netuid 横截面验证（按 24h 成交量自动选活跃子网，也可 `--netuids 13,18,45` 指定）：
```bash
python -m validation.cross_section --n 20 --days 60
```

## 输出示例（实测 2026-12-23，netuid 13，60 天窗口，接入 SN22 + SN88 后）

```
[1/6] PIT 落盘: data/factors/taoswap_13.jsonl  audit={"total": 548, ...}
[2/6] 样本: 548 条记录 / 59 个日度收益
[3/6] SN13 不可用（464），跳过；链上因子链完整
[4/6] Desearch SN22 社媒: {'query': 'bittensor OR $TAO', 'days': 14, 'days_ok': 14, 'posts': 501, 'cost_usd': 0.07875, 'failed_days': []}
[5/6] Investing88 SN88 基金净值因子: 440 条 -> data/factors/investing_88.jsonl
[6/6] WF 抗同质化选择（逐日 train-only）: inv_ret_mean_a0=13d, inv_ret_mean_a1=8d, emission_value=7d, active_miners=5d, top10_share=5d, x_verified_share=4d, inv_breadth_a1=2d, inv_ret_med_a0=2d, inv_ret_disp=2d, inv_ret_med_a1=2d, x_avg_engagement=2d, holders_count=1d, inv_breadth_a0=1d
[6/6] WF 回测 + Dashboard:
      策略 -8.17% vs 基线 -2.69% (54 测试日, 34 次换仓, 10.0bps)
      显著性（策略日收益符号翻转置换）: mean=-0.1028% t=-0.61 p=0.781 n=53
```

- 落盘 548 条 chain_data；walk-forward 逐日只用 t 之前样本做 IC + 独立性（`rho_cut=0.9`）筛选，剔除同源副本；
- SN13 端点 464 期间自动跳过，链上链路不受影响；
- 该数字是 pipeline 演示，不是绩效承诺；置换检验 p=0.781，**不显著**（如实披露）；
- Dashboard 增加逐日 train-only 因子 IC 表与候选因子相关性热图（样本内描述性）。

## PIT 红线

- 所有信号必须带源时间戳才能进因子库；「用今天的 API 响应填历史日期」是前瞻偏差。
- `last_update` 是 tempo 内偏移，不是绝对时间；`updated_at_block` 是区块高度，经 Taoswap `/blocks/{block}/` 映射为 Unix 秒后才进库（映射失败则跳过，不伪装时间）。
- `pit_store.read(name, as_of=T)` 只返回 `timestamp <= T` 的记录；回测走 `validate.walkforward.prepare_dataset` 只读 store，严禁越过 as_of。
- `validation.diversity.score()` 默认全样本，仅作描述统计；交易用选择必须走 `walkforward.run` 的逐日 train-only 选择。

## 披露

本项目为已有量化研究框架（github.com/ChengFoon0602/quant）的参赛延伸，仅新增代码在此公开仓库，不复制私有仓库内容。
