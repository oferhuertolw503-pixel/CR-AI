# CR-AI

《部落冲突：皇室战争》(Clash Royale) 的 AI 对战研究与训练平台。

## 这是什么

一个**离线优先、可复现**的对战智能体研究项目，目标分三层推进：

1. **调研与选型**：盘点当前可用的自动对战/自动决策方案（视觉感知派、离线模拟器派、LLM Agent 派），确定技术路线。
2. **对战模型训练**：在可控环境（自建/开源对战引擎）中做模仿学习 → 强化学习（self-play）→ 评估（ELO/胜率/决策质量）。
3. **对战分析**：把真实对局数据（公开 API 对局日志、回放）转成结构化数据集，做卡组/时点/圣水交换的统计与可视化分析。

## 当前阶段

**M0 · 调研与立项**（✅ 已完成，2026-12）

- 总体调研报告：[docs/00-总体调研报告.md](docs/00-总体调研报告.md)
- 技术路线深度对比：[docs/01-技术路线对比.md](docs/01-技术路线对比.md)
- 创新点地图：[docs/02-创新点地图.md](docs/02-创新点地图.md)
- 分主题调研（12 篇）：[docs/research/](docs/research/README.md)
- 实验复现报告：[docs/reproduction/REPORT.md](docs/reproduction/REPORT.md)（`experiments/run_all.py` 一键重跑）
- 外部项目复现：[docs/reproduction/EXTERNAL_PROJECTS.md](docs/reproduction/EXTERNAL_PROJECTS.md)（11 个项目：1 个完整跑通、2 个离线可验证、6 个部分验证、2 个阻塞）
- Mac 环境搭建：[docs/SETUP-macos.md](docs/SETUP-macos.md)（一条命令：bash scripts/mac_bootstrap.sh）
- 路线图：[docs/ROADMAP.md](docs/ROADMAP.md)
- 架构：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## 目录结构

```text
docs/               调研报告、架构、路线图
src/cr_ai/
  data/             数据采集（官方 API、公开数据集）、回放解析、数据集构建
  env/              对战环境封装（离线引擎适配、观测/动作空间）
  perception/       屏幕视觉状态估计（YOLO/跟踪/模板匹配）
  policy/           决策模型（BC / PPO / 搜索类基线）
  eval/             评估（ELO、胜率矩阵、决策回放）
  analysis/         对局统计与可视化分析
scripts/            命令行入口（采集、训练、评测）
configs/            实验配置
```

## 合规声明

本项目定位为**研究与分析**用途：

- 默认只使用**离线模拟引擎**和**公开数据 / 官方 API**，不接入真实游戏账号做自动对战；
- 不使用、不分发游戏客户端破解、内存修改或规避反作弊的手段；
- 训练产出的模型与实验数据仅用于技术研究，实际接入线上对战需自行评估 Supercell 服务条款与账号风险。

## 开发

```bash
# 依赖（示例：核心 + 训练）
python -m pip install -e ".[train,dev]"
# 或按需安装感知/环境依赖
python -m pip install -e ".[vision,sim]"
```

Git 工作流：`main` 为稳定分支；功能开发走 `feat/<topic>` 分支，PR 合并。
