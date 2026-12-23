# Demo 视频分镜脚本（3 分钟）

展示目标：一条命令跑通全链，证明「链上 + 子网产出（SN22 / SN88）→ PIT 落盘 → 抗同质化选择 → WF 净值对照」可复现。
录屏口径：终端 + 浏览器并排；所有数字为实测值（2026-12-23，netuid 13，60 天窗口）。

## 0:00–0:20 开场（浏览器，静态）

屏幕：README 顶部 + 数据源状态表。
口播要点：
- 「这是 Bittensor Global Hackathon Track 3 的原型：用子网产出与链上数据做另类信号，用严格 PIT + walk-forward 验证。」
- 「数据分两类：Taoswap / RPC 的链上数据，以及两条真子网产出——SN22 Desearch 的 X 搜索指数、SN88 Investing88 的去中心化基金净值；SN13 端点当前 464，平台侧临时故障，代码自动降级跳过。」
- 「我不把降级写成已集成：SN13 在 README 里如实标『待接入』。」

## 0:20–0:55 一键跑通（终端）

命令：
```
cd "D:\桌面文件\hackathons\bittensor global hackathon"
chcp 65001
python demo.py --netuid 13 --days 60
```

预期输出（逐条指给观众）：
- `[1/6] PIT 落盘`: total=548 条 chain_data，md 侧车记录 fetched_at/min_ts/max_ts → 每条信号带源时间戳。
- `[2/6] 样本`: 548 条记录 / 59 个日度收益。
- `[3/6] SN13`: 464 跳过 → 降级不影响主链。
- `[4/6] Desearch SN22`: 14 天 501 帖 ≈ $0.079，写 `desearch_22.jsonl`。
- `[5/6] Investing88 SN88`: 440 条 `inv_*` 因子，写 `investing_88.jsonl`（免 key）。
- `[6/6] WF`: 逐日 train-only 选择因子 → 策略 −8.17% vs 基线 −2.69%，54 测试日、34 次换仓、10bps 双边成本；置换检验 p=0.781（不显著，如实披露）。

## 0:55–1:35 Dashboard（浏览器打开 dashboard/report.html）

操作：打开本地 HTML，滚动展示。
口播要点：
- 「这是自包含 HTML，内嵌 JSON + Canvas，零外部依赖，离线可看。」
- 指出净值曲线两条线：基线与策略都下行，策略更差 → 「这是失败对照，不是包装出来的业绩」。
- 指出因子 IC 表与相关性热图：SN22 的 `x_*` 与 SN88 的 `inv_*` 因子已入选候选池并参与逐日筛选。
- 「口径声明：60 天单目标演示，目的是证明 pipeline 能跑通并产出可审计对照，不是绩效结论。」

## 1:35–2:20 PIT 红线与抗同质化（终端/代码窗口）

演示点（每段 10–15 秒）：
1. `pit_store.py` 的 `read(name, as_of=T)`：只返回 timestamp <= T 的记录 → 「回测绝不越过 as_of」。
2. `contract.py` 的 `parse_ts`：ISO 日期 '2026-12-09' 按 UTC 零点解析 → 「每个因子带源时间戳才进库」。
3. `adapters/rpc.py` 的 block→timestamp 映射：`last_update` 是 tempo 内偏移 → 用 `updated_at_block` 作 block 序时间轴。
4. `validation/diversity.py` 自检：copy_dup 的 rho_max=0.9886 被拒 → 「同源副本进不了因子库」。
5. 新接入两条子网：`adapters/desearch.py`（X 搜索按 UTC 日翻页聚合）、`adapters/investing88.py`（基金净值按 UTC 日横截面聚合）。

## 2:20–2:50 提交物与合规（浏览器，静态）

屏幕：仓库文件树 + README 披露段。
口播要点：
- 「仓库全部新增代码，README 明确披露这是既有 quant 框架的参赛延伸，不复制私有仓库。」
- 「密钥只走环境变量 / 被 gitignore 的 .env，git 里没有 key。」
- 「SN13 恢复后设 MC_API 即可纳入社媒信号，无需改代码。」

## 2:50–3:00 收尾

口播：「两条子网产出已接入，一条命令可复现；所有数字来自实测，不粉饰降级。下一步录正式 Demo 并开放社区复现。」

## 录制注意事项

- Windows 控制台中文会乱码（GBK）；终端演示先 `chcp 65001` 切 UTF-8 再录。
- 录屏前先跑一次 `python demo.py --netuid 13 --days 60` 预热，之后用 `--offline` 演示可避免等待网络请求。
- 数字口径固定：548 条 chain_data、42 条 SN22 因子、440 条 SN88 因子、−8.17% / −2.69%、54 测试日、34 次换仓、10bps、p=0.781。
