# Mac（Apple Silicon）环境搭建与复现

> 目标机器：MacBook Air 13.6" M5 / 16 GB 统一内存 / macOS。
> 用途：把 RoyaleGym 全家桶（royalesim + royalegym + royalelearn + royaleimitate）和 ClashRoyaleEnv 跑起来，作为**训练机**；Windows + WSL2 继续当实验/评测/分析机。
> 结论先说：**Mac 能原生跑整套训练栈（royalesim 有 macosx_11_0_arm64 轮子，torch 有 arm64 轮子并支持 MPS）**，不能跑需要 Android 模拟器的项目（MuMu/BlueStacks 没有 macOS 版），也不能跑 KataCR（要 Linux + scrcpy V4L2）。

## 0. 为什么用 Mac 做训练机

| 项 | Windows（现状） | MacBook Air M5 |
|---|---|---|
| torch 加速 | 默认装到 **CPU 版**；CUDA 轮 2.75 GB，本机镜像下载只有 ~0.5 MB/s（约 80 分钟） | **arm64 轮子直接 pip 装**，MPS 可用（torch 2.15 有 macosx_14_0_arm64 轮） |
| royalesim | ✅ Windows 轮（已装 0.1.67） | ✅ macosx_11_0_arm64 轮（cp310-abi3） |
| royalegym / royalelearn | ✅（纯 Python） | ✅（纯 Python） |
| ClashRoyaleEnv（C++） | 需 WSL2（已构建通过） | ✅ 官方支持 macOS，可直接 cmake 构建（需 cmake + Xcode CLT） |
| Android 模拟器 | MuMu/LDPlayer 可装（Windows） | ❌ 无 macOS 版 |
| 16 GB 内存 | — | 训练时注意 n_envs/trunk 规模 |

## 1. 一键搭建（约 10 分钟）

\`\`\`bash
# 1) 基础工具
xcode-select --install          # 若无
brew install python@3.12 cmake   # 或用 uv：curl -LsSf https://astral.sh/uv/install.sh | sh

# 2) 仓库
git clone https://github.com/oferhuertolw503-pixel/CR-AI.git
cd CR-AI

# 3) Python 3.12 虚拟环境（royalegym 官方推荐 3.12）
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip

# 4) 整套栈（会自动带 torch 的 macOS arm64 轮）
pip install "royalegym[all]"

# 5) 验证 MPS + 跑基准
python -c "import torch; print('mps:', torch.backends.mps.is_available(), torch.__version__)"
python scripts/bench_engine.py 18000
python scripts/smoke_env.py 3
\`\`\`

预期输出（对照 Windows 本机实测）：

| 指标 | Windows 实测 | Mac 预期 |
|---|---|---|
| 引擎空场 | 385,961 ticks/s | 20–80 万 ticks/s（M5 单核更强，量级相近或更高） |
| 环境吞吐 | 1,736 step/s | 1,500–3,000 step/s |
| 一局耗时 | 0.19–0.37 s | 0.15–0.35 s |

## 2. 训练：先 smoke，再正式跑

\`\`\`bash
# 生成配置（laptop profile 面向 4GB 显存笔记本；M5 16GB 统一内存可放宽）
python -m royalelearn config --profile laptop -o configs/mac.json

# 关键改动（编辑 configs/mac.json）：
#   net.device            -> "mps"        （先确认 MPS 可用；不确定就用 "cpu"）
#   net.autocast_dtype    -> "float32"    （Mac 上 bf16 支持视 torch 版本而定，先用 float32）
#   net.channels          -> 64
#   net.blocks            -> 4
#   rollout.workers       -> 4
#   rollout.games_per_worker -> 16
#   ppo.minibatch_size    -> 1024          （16GB 内存限制）
#   ppo.timesteps_per_iteration -> 8192

# 先跑 1 个迭代验证闭环
python -m royalelearn train --config configs/mac.json
\`\`\`

> 注意：royalelearn 要求配置文件已提交到 git；新建的 config 先 \`git add\` 再跑，否则会被拒绝（加 \`--allow-dirty\` 可跳过）。
> 若 MPS 上出现确定性/数值问题，把 \`net.device\` 改回 \`"cpu"\`——CPU 也能跑，只是慢。

## 3. 可选：构建 ClashRoyaleEnv（搜索实验用）

\`\`\`bash
brew install cmake pybind11 catch2
cd ~/ClashRoyaleAi          # git clone https://github.com/itzik123/ClashRoyaleAi
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DPython_EXECUTABLE=$(which python3)
cmake --build build -j
ctest --test-dir build --output-on-failure
python tools/benchmark/bench_engine.py --seeds 20 --reps 7
\`\`\`

Windows/WSL 实测：configure 2.7 s、编译 49 s、737 测试全过、**3.45 ms/局、snapshot 2.19 µs**。Mac 上应该在同一量级。

## 4. 两台机器怎么分工

| 任务 | 放哪台 | 理由 |
|---|---|---|
| 长时 PPO 训练 | **Mac**（MPS） | 不用折腾 CUDA 轮，插电即可跑 |
| 行为克隆 / 数据分析 | 两台都行 | 纯 CPU/Python |
| 搜索实验（ClashRoyaleEnv） | Mac 或 Windows/WSL | 都构建过，Mac 更干净 |
| 模拟器相关（py-clash-bot / BuildABot / ClashGPT / FirstLight） | **Windows** | 只有 Windows 有 MuMu/LDPlayer |
| 仓库/文档/评测协议 | Windows（主） | 已在这里 |

两台机器用 git 同步：实验配置和结果提交到仓库，大文件（checkpoint、数据集）走 \`runs/\`（已 gitignore）或网盘。

## 5. 16 GB 内存的注意事项

1. \`n_envs\` × \`games_per_worker\` 不要超过 64 局并行（每局约 15–20 MB）。
2. \`ppo.minibatch_size\` 控制在 1024 以内；OOM 时先降 batch 再降 channels。
3. BC 克隆时 \`cache=True\` 会写几十 GB 的 packed rows，16GB 内存机器建议 \`cache=False\` 或分批。
4. 同时开 Chrome/IDE 会吃掉 4–6 GB，训练前关掉。

## 6. 需要反馈什么

在这台 Mac 上跑完后，把下面这些贴回来，我据此更新文档里的「Mac vs Windows」对照表：

\`\`\`bash
python -c "import torch,platform;print(platform.machine(), torch.__version__, torch.backends.mps.is_available())"
python scripts/bench_engine.py 18000 | tail -3
python scripts/smoke_env.py 3
ls runs/                      # 训练产物
\`\`\`
