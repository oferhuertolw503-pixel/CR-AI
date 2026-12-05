# experiments · 实验复现

复现 docs/research/05、08、12 与 docs/01、02 中引用的本机实验。每个实验在独立子进程里跑，结果落在 experiments/records/<run_id>/，报告渲染到 docs/reproduction/REPORT.md。

## 环境

    py -3.13 -m venv .venv
    .venv\Scripts\python.exe -m pip install "royalegym[all]"

Python 3.12 是官方推荐版本；本机在 3.13.14 上验证通过。注意 pip 默认装的是 CPU 版 torch，GPU 训练需另装 CUDA 轮（见 docs/research/12）。

## 运行

    .venv\Scripts\python.exe experiments\run_all.py             # 全部（约 15 分钟）
    .venv\Scripts\python.exe experiments\run_all.py --only e1,e2 # 指定
    .venv\Scripts\python.exe experiments\make_report.py          # 渲染 REPORT.md

## 实验清单

| 编号 | 内容 | 依赖数据 | 耗时 |
|---|---|---|---|
| e1 | 引擎空场吞吐（royalesim） | — | 1 s |
| e2 | 完整环境吞吐（royalegym，3 局） | — | 2 s |
| e3 | 快照/回滚与前向模拟预算 | — | 4 s |
| e4 | 数据分析脚本可复现性（6 个脚本） | data/raw 的 4 个 IL_Replay shard | 10–15 min |
| e5 | IL 数据管道（from_replays） | 自动从 HF 下载 | 2–5 min |
| e6 | PPO 训练闭环（configs/smoke-tiny.json） | — | 1–3 min |

## 数据准备（e4）

    .venv\Scripts\python.exe experiments\prepare_data.py

e4 需要 IL_Replay 的 replays 分片（脚本会从 Hugging Face 下载并跳过已存在的文件）：

    data/raw/replays_part-000000.parquet
    data/raw/il/replays_part-000001..3.parquet

可从 Hugging Face 下载：https://huggingface.co/datasets/VanguardX101/IL_Replay/tree/main/replays
单个分片约 16–17 MB。

## 判定标准

- e4（确定性）：忽略 seconds 等计时字段后，产物必须逐字段一致，否则判为不可复现。
- e1/e2/e5/e6（计时/吞吐）：同机重复测量，中位数与文档值偏差在 ±25% 内视为复现。
- e3：受机器负载影响较大，结论以「量级」为准（0.5 s 内可做几十到上百次 rollout）。
