# Demo 视频分镜脚本（实际成片 `docs/demo.mp4`，2:09，静音画面；旁白/字幕待后期加）

展示目标：一条命令跑通全链，证明「链上 + 子网产出（SN22 / SN88）→ PIT 落盘 → 抗同质化选择 → WF 净值对照」可复现。
录屏口径：真实屏幕录制，终端 + 浏览器。所有数字为实测值（2026-12-23，netuid 13，60 天窗口）。
SN6 / SN13 端点暂不可用，本版已明确放弃，不进演示。

## 画面顺序（自动录屏，按成片时间轴）

1. **0:00–0:21 终端**：键入并运行 `python demo.py --netuid 13 --days 60 --offline`，展示 5 步输出：
   - `[1/5]` 读取 PIT 快照 `taoswap_13.jsonl`：548 条 chain_data，audit 含 fetched_at/min_ts/max_ts。
   - `[2/5]` 样本：548 条记录 / 59 个日度收益。
   - `[3/5]` Desearch SN22 离线快照：42 条 `x_*` 因子。
   - `[4/5]` Investing88 SN88 离线快照：440 条 `inv_*` 因子。
   - `[5/5]` WF 逐日 train-only 选择：`inv_ret_mean_a0=13d, inv_ret_mean_a1=8d, emission_value=7d, ... x_verified_share=4d ...`
   - `[5/5]` 策略 −8.17% vs 基线 −2.69%（54 测试日, 34 次换仓, 10bps）；置换检验 mean=−0.1028% t=−0.61 p=0.781。

2. **0:21–0:43 Dashboard（`dashboard/report.html`）**：缓慢滚动展示
   - 指标表（总收益 / 最大回撤 / Sharpe）、换仓次数、逐日选中因子、显著性；
   - 净值曲线（策略 vs 基线，均下行，策略更差，如实呈现）；
   - 因子 IC 表（train-only，逐日）与 20×20 相关性热图；
   - 候选池含 SN22 `x_*` 与 SN88 `inv_*` 因子。

3. **0:43–1:49 Pitch deck（`docs/pitch.html`）**：1–10 页自动翻页（每页约 6.5 秒）
   - 问题定义 → pipeline → 数据源（四类源）→ PIT 纪律 → 抗同质化评分 → WF 对照 → 诚实边界 → 竞争优势 → 路线图。

4. **1:49–1:57 终端**：`python -m pytest -q` → `24 passed`。

5. **1:57–2:09 收尾**：回到 Dashboard 顶部，停在指标表 + 净值曲线。

## 旁白要点（供后期配音）

- 开场：「这是 Bittensor Global Hackathon Track 3 的 Bittensor 另类信号原型：把子网产出和链上数据做成可审计的另类信号因子。」
- 数据源：「链上用 Taoswap + RPC；真子网产出接入两条：SN22 Desearch 的 X 搜索指数（3 个因子）、SN88 Investing88 的去中心化 AUM 基金净值（6 类因子，免 key）。SN6 503 / SN13 464 持续不可用，本版已放弃，不伪造数据。」
- 方法：「所有因子带源时间戳落盘为 PIT 快照；回测只用 t 时刻可见的数据，扩张窗训练、逐日做秩相关 IC + 独立性筛选（ρ_cut=0.9）、双边 10bps 成本。」
- 诚实边界：「策略 −8.17% 跑输基线 −2.69%，置换检验 p=0.781 不显著。这是可审计 pipeline 的演示，不是绩效承诺——我们把失败结果也放出来。」
- 复现：「一条命令、24 个 pytest 用例、全部数字来自实测。」

## 录制注意事项

- 终端先用 `chcp 65001` 切 UTF-8；演示用 `--offline` 避免网络等待，画面统一。
- 录屏前先确认 `dashboard/report.html` 与 `docs/pitch.html` 已与 README 同步（2026-12-23 已同步）。
- 原始录屏：`docs/demo_raw.mp4`（gitignore）；最终成片：`docs/demo.mp4`（2520×1680、20fps、静音）。
- 成片已按上述顺序自动录制完成（2026-12-23）；下一步在剪辑软件里配旁白/字幕并上传。
