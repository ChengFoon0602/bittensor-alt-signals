# Demo 视频分镜脚本（3 分钟）

展示目标：一条命令跑通全链，证明「子网/链上另类信号 → PIT 落盘 → 抗同质化评分 → WF 净值对照」可复现。
录屏口径：终端 + 浏览器并排；所有数字为实测值（2026-12-14，netuid 13，60 天窗口）。

## 0:00–0:20 开场（浏览器，静态）

屏幕：README 顶部 + 数据源状态表。
口播要点：
- 「这是 Bittensor Global Hackathon Track 3 的原型：用子网/链上数据做另类信号，用严格 PIT + walk-forward 验证。」
- 「今天演示一条命令从零到出图。三个数据源：Taoswap 链上经济数据、Bittensor RPC 治理数据、Macrocosmos SN13 社媒——SN13 端点当前 464，平台侧临时故障，代码自动降级跳过，链上链路不受影响。」

## 0:20–0:55 一键跑通（终端）

命令：
```
cd D:\桌面文件\hackathons\bittensor-alt-signals
set PYTHONPATH=.
python demo.py --netuid 13 --days 60
```

预期输出（逐条指给观众）：
- `[1/4] PIT 落盘`: total=548 条 chain_data，审计字段 min_ts/max_ts 齐全 → 说明每条信号带源时间戳。
- `[2/4] 抗同质化评分`: 9 个因子筛出 alpha_in_pool / moving_price / top10_share / holders_count；copy_dup 类副本会被 rho_max 剔除（自检截图可后置）。
- `[3/4] SN13`: 显示 MC_API not set 或 464 跳过 → 指出口播：降级不影响主链。
- `[3/4] WF 回测`: 策略 +2.56% vs 基线 -17.61%，54 测试日、17 次换仓、10bps 双边成本。

## 0:55–1:35 Dashboard（浏览器打开 dashboard/report.html）

操作：打开本地 HTML，滚动展示。
口播要点：
- 「这是自包含 HTML，内嵌 JSON + Canvas，零外部依赖，离线可看。」
- 指出净值曲线两条线：灰线基线（买入持有）下行，蓝线策略在成本后仍为正。
- 「注意：这是 60 天单子网演示，作用是证明 pipeline 能跑通并产出对照，不是绩效结论——Pitch 里会如实标注。」

## 1:35–2:20 PIT 红线与抗同质化（终端/代码窗口）

演示点（每段 10–15 秒）：
1. `pit_store.py` 的 `read(name, as_of=T)`：只返回 timestamp <= T 的记录 → 「回测绝不越过 as_of」。
2. `contract.py` 的 `parse_ts`：ISO 日期 '2026-12-09' 按 UTC 零点解析 → 「每个因子带源时间戳才进库」。
3. `adapters/rpc.py` 第 28–30 行注释：`last_update` 是 tempo 内偏移 → 用 `updated_at_block` 作 block 序时间轴。
4. `validation/diversity.py` 自检：copy_dup 的 rho_max=0.9886 被拒 → 「同源副本进不了因子库」。

## 2:20–2:50 提交物与合规（浏览器，静态）

屏幕：仓库文件树 + README 披露段。
口播要点：
- 「仓库全部新增代码，README 明确披露这是既有 quant 框架的参赛延伸，不复制私有仓库。」
- 「密钥只走环境变量 MC_API，git 里没有 key。」
- 「SN13 恢复后设 MC_API 即可纳入社媒信号，无需改代码。」

## 2:50–3:00 收尾

口播：「Checkpoint #2 原型完成，一条命令可复现。下一步补 Pitch deck 与正式提交。」

## 录制注意事项

- Windows 控制台中文会乱码（GBK），但 JSONl 数据是 UTF-8 正常的；终端演示可设 `chcp 65001` 切 UTF-8 再录。
- 录屏前先跑一次 `python demo.py` 预热，避免观众等待网络请求（约 3–5 秒）。
- 数字口径固定：548 条落盘、4 个入选因子、+2.56%/-17.61%、54 测试日、17 次换仓、10bps。
