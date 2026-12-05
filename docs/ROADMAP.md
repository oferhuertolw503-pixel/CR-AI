# 路线图

> 更新：2026-12-05。里程碑以「可验收产物」定义，不以时间定义。

## M0 · 调研与决策（✅ 完成 2026-12-05）

**目标**：弄清当前 CR AI 自动对战的技术路线、可用工具与数据，形成可执行的技术选型。

- [x] 克隆仓库、搭建目录骨架、确认本机工具链（Python 3.13 / git / RTX 5060 Laptop）
- [x] 摸底主流项目：RoyaleGym 全家桶、FirstLight_CR / Zero、RoyaleFish、ClashAI、daybreak-cr、ClashGPT、claude-royale、py-clash-bot
- [x] 本地实测：`royalesim` 安装 + 引擎吞吐基准（`scripts/bench_engine.py`）
- [x] 四份分主题调研报告（docs/research/01–04）+ 本地实测（docs/research/05）
- [x] 总体调研报告（docs/00）+ 架构（docs/ARCHITECTURE.md）+ 路线图（本文件）

**验收**：`docs/00-总体调研报告.md` 能让一个没接触过 CR AI 的工程师在 30 分钟内知道「该用什么、怎么做、风险在哪」。

## M0.5 · 深度调研（✅ 完成 2026-12-05）

- [x] 训练栈源码级剖析（RoyaleGym / RoyaleLearn / ClashRoyaleEnv / FirstLight）
- [x] 感知与决策技术细节（KataCR / ClashGPT / clash-jev / claude-royale / 2026 VLM agent）
- [x] 数据集实分析（IL_Replay 2 万场抽样、动作不平衡、sim2real gap 量化）
- [x] 真机注入与内存读取技术解剖
- [x] 跨领域可迁移技术（AlphaStar / CFR / PSRO / MuZero）
- [x] 社区生态与需求缺口
- [x] 本机实验：引擎 / 搜索预算 / IL 管道 / PPO 闭环
- [x] 产出：[01 技术路线对比](01-技术路线对比.md) + [02 创新点地图](02-创新点地图.md)

## M1 · 数据管道与分析基线

**目标**：把 IL_Replay 变成可查询的本地数据集，产出第一份对局分析报告。

- 下载 `IL_Replay` 子集（先 1–2 个 shard，约数千局）
- `data/` 实现：parquet 读取 → 规范化 schema → 按 `replay_tag` 分组划分 → 缓存
- `analysis/` 实现：卡组出现率、圣水曲线、出牌时点分布、胜负相关特征
- 产出 `reports/analysis-001.md` + 图表

**验收**：`python -m cr_ai.analysis.stats --dataset <path>` 一条命令出报告；划分无泄漏（同局不同侧不跨集）。

## M2 · 环境与基线智能体

**目标**：跑通「引擎 → 环境 → 随机/规则基线 → 对局评测」闭环。

- `env/` 封装 royalesim（直接）与 royalegym（可选），统一 `reset/step/mask`
- 基线：随机合法动作、贪心推塔、固定卡组脚本
- `eval/` 实现 ELO / 胜率矩阵，跑 1000 局基线对战
- 产出 `docs/experiments/002-baselines.md`（含本机吞吐与耗时）

**验收**：两条命令 —— `run_match(a, b)` 与 `evaluate(pool)` —— 可复现历史结果。

## M3 · 模仿学习（IL）

**目标**：从人类对局克隆一个可用策略。

- 用 `royaleimitate`（或自研）把回放重建为 (obs, action) 序列，缓存到磁盘
- BC 训练：验证集 NLL、放牌命中率（tile 误差）、非法动作率
- 与基线对战：胜率、平均塔血差

**验收**：IL 模型对随机基线胜率 > 80%，非法动作率 < 1%，推理延迟 < 20 ms/步。

## M4 · 强化学习（PPO + self-play）

**目标**：在 IL 基础上用 self-play 提升，并用 ladder 证明「新版本确实更强」。

- PPO 训练：reward = 胜负 + 塔血 + 圣水效率（避免奖励被 hack）
- 对手池：历史快照 + 规则基线 + 脚本化 meta 卡组（league/PFSP）
- 梯子评估：冻结快照 ELO 曲线
- 产出 `docs/experiments/004-ppo.md`（曲线、胜负矩阵、失败案例分析）

**验收**：PPO 版本对 IL 初始版胜率 > 55%（>2000 局，置信区间不跨 50%）。

## M5 · 分析平台与工程化

**目标**：让「训练/分析」变成可持续迭代的工程，而非一次性脚本。

- 决策回放可视化（RoyaleViser 或自研网页）
- 卡组 meta 报告自动生成；对局诊断（哪一步失误）
- CI：单测 + smoke 训练；模型与数据集版本管理
- 文档化 API（policy service：obs → action JSON）

**验收**：新增一个卡组/奖励函数只需改配置，不需要改核心代码。

## 可选研究线（不进主路径）

- **R1 高保真引擎**：FirstLight 式原生 APK 探针（保真度最高，但需自备 APK、MuMu、注壳；法律与账号风险高）。
- **R2 纯 self-play / AlphaZero**：FirstLight-Zero 在单卡组镜像上证明可行，可作为 M4 的对照实验。
- **R3 视觉感知**：ClashGPT 式 YOLO + PPO，用于真实客户端或录像；仅在需要「看屏幕」时启动。
- **R4 LLM Agent**：claude-royale 式多智能体（感知/决策分工），研究自然语言策略解释性，非性能路线。

## 硬件与预算（本机）

- i7-14650HX（16C/24T）、31.6 GB RAM、RTX 5060 Laptop、D 盘可用 ~200 GB。
- 参考：RoyaleLearn 官方在 RTX 3050 4GB 笔记本上，一个 PPO 迭代 ≈ 9 分钟（2 workers × 24 battles，8192 timesteps）。本机应不慢于此。
- 结论：M1–M3 可在本机完成；M4 长训练建议按「小时级」切分，用 checkpoint 续训。
