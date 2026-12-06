# 外部项目复现总结

> 日期：2026-12-06 · 覆盖 11 个外部项目
> 详版：[ext-royalesim.md](ext-royalesim.md)（ClashAI / RoyaleFish）· [ext-native-engine.md](ext-native-engine.md)（ClashRoyaleAi / FirstLight 系 / daybreak-cr）· [ext-vision.md](ext-vision.md)（KataCR / ClashGPT / py-clash-bot / BuildABot）· [ext-clashroyaleenv.md](ext-clashroyaleenv.md)（WSL 构建攻坚）
> 本机环境：Windows 11 / i7-14650HX / 31.6 GB / RTX 5060 Laptop（仅 CPU torch 2.15）/ Python 3.13；**无 Android 模拟器、无游戏 APK、无 Android SDK/NDK、无 MSVC**；WSL2 Ubuntu 24.04（g++ 13 / cmake 3.28）。

## 0. 一句话结论

11 个项目里，**只有 ClashRoyaleAi 的核心引擎在本机完整跑通了（构建 + 737 个测试 + 官方 bench，WSL 零改代码）**；其余 10 个要么需要 Android 模拟器 + 游戏客户端（FirstLight、py-clash-bot、BuildABot、ClashGPT、KataCR），要么仓库不含训练产物（ClashAI 的 checkpoint、FirstLight 的源码残片），要么依赖 2024 年的旧 CUDA 栈（KataCR）。**但每个项目都有可离线验证的部分**，其中 4 项产出可以直接用于后续分析：**ClashRoyaleEnv 的 3.45 ms/局引擎与 2.19 µs 快照**、**RoyaleFish 的 12.67M 策略权重（CPU 可加载、可在 RoyaleSim 里跑）**、**py-clash-bot 的 168 个离线单测**、**BuildABot 的 ONNX 单位识别模型**。

## 1. 总表

| 项目 | 类型 | 状态 | 本机验证到的程度 | 主要阻塞 |
|---|---|---|---|---|
| [ClashAI](https://github.com/vegetableleaf/ClashAI) | 离线训练 | ⚠️ 部分 | 独立 venv 装好；引擎 reset / 12 次合法出牌 / obs 编码全通 | 缺 checkpoint 与 ghost pool（作者未发布） |
| [RoyaleFish](https://github.com/fabiospalla9-tech/RoyaleFish) | 离线训练 | ⚠️ 部分 | 12.669M 权重**真实在仓库**，CPU 前向成功；纯 RoyaleSim 自对战跑完 1827 tick | 完整联赛评测需 V4 native_runner + CUDA |
| [ClashRoyaleAi](https://github.com/itzik123/ClashRoyaleAi) | C++ 引擎 | ✅ **跑通** | WSL 零改代码构建成功；737 测试全过；bench **3.45 ms/局、snapshot 2.19 µs** | 无（只需本地 pybind11/Catch2） |
| [FirstLight_CR](https://github.com/Jaasssoooonnnnn/FirstLight_CR) | 真引擎 | ❌ 阻塞 | 仅拿到 README + checkpoints 残片，源码未克隆成功 | 需 Null's Royale APK + MuMu + JDK/NDK/SDK |
| [FirstLight-Zero](https://github.com/Jaasssoooonnnnn/FirstLight-Zero) | 真引擎 | ❌ 阻塞 | 同上 | 同上 |
| [daybreak-cr](https://github.com/jason-xii/daybreak-cr) | 真引擎 | ⚠️ 部分 | 克隆 + numpy/torch 安装成功 | tests 依赖 POSIX resource/fcntl，Windows 不可跑 |
| [KataCR](https://github.com/wty-yy/KataCR) | 视觉 | ❌ 阻塞 | 克隆成功；权重可从 Drive 下（30%/45s） | jaxlib 0.4.26 / paddle-gpu 2.6.1 在 py3.13 无 wheel |
| [ClashGPT](https://github.com/EzraGil08/ClashGPT-Autonomous-Clash-Royale-Artificial-Intelligence) | 视觉 | ⚠️ 部分 | 7 个核心模块可导入；49 维动作掩码用合成数据验证通过 | 仓库无权重；env 需 ultralytics + 模拟器 |
| [py-clash-bot](https://github.com/pyclashbot/py-clash-bot) | 自动化 | ✅ 离线可验证 | **168 passed / 1 skipped**（21 s，Python 3.12 venv） | 端到端需 ADB + 模拟器 |
| [BuildABot](https://github.com/Pbatch/ClashRoyaleBuildABot) | 自动化 | ⚠️ 部分 | PyPI 1.2.0 导入 OK；**unit.onnx CPU 推理返回结果** | 实例化 bot 需 ADB 设备 |
| [Hasty-CR](https://github.com/hastylmao/Hasty-CR) | 真引擎 | 未尝试 | 与 daybreak-cr 同类（内存读取 + 真引擎） | 同上 |

## 2. 分组结论

### 2.1 离线可验证组（RoyaleSim 系）

**ClashAI**：环境与代码质量都不错——独立 venv 装好 torch 2.15/cpu、royalesim 0.1.67、royalegym 0.1.35；ROYALE_RUNTIME=unpinned-linux 能绕过 pin 校验直接用本机版本；无 checkpoint 的最小路径（建局 → 出牌 → 观测编码）**跑通**。README 的 smoke 失败在 icebow/data/pipeline/s1_icebow_v6aug_s1.pt 不存在，属**作者未发布训练产物**，不是环境问题。→ 价值：它的 obs_contract.py、奖励设计与 ghost pool 结构可作为我们的参考实现。

**RoyaleFish**：最大的惊喜——models/*.pt **是真实权重（非 LFS）**，royalefish12m/load.py 在 CPU 上加载 12.669M 参数模型并完成前向（hidden 33×384、logits 8、pos_logits 576）；training/rl_env.py 的纯 RoyaleSim 自对战**跑完整局**（1,827 tick，winner=0，183 次决策）。→ 价值：**这是一个现成的、可加载的卡组专家策略，可以直接当 baseline 对手或蒸馏教师**，是我们后续分析最值钱的现成资产。

### 2.2 需要原生工具链组

**ClashRoyaleAi**：**本机唯一完整跑通的项目**。Windows 无 MSVC/SDK，改走 WSL2；GitHub 443 在 WSL 不通，于是从 Windows 侧下载 pybind11 v2.11.1 / Catch2 v3.7.1 源码 tarball，用 CMake 的 -DFETCHCONTENT_SOURCE_DIR_* 指向本地目录——**CMakeLists 一行未改**。结果：configure 2.7 s、编译 158/158 target 49 s、**737 个测试 736 passed + 1 个已知 [!shouldfail]**、Python 扩展可 import（132 张卡）。官方 bench（20 seeds × 7 reps，未改动）：**fast 1.84 µs/tick = 3.45 ms 一整局**、full 2.20 µs/tick = 4.12 ms、**snapshot 2.19 µs（Python 口径）/ 0.9–1.1 µs（C++ 口径）**；对照它宣称的「约 10 ms/局」「6.9 µs 快照」，本机快 2.6–3.2 倍。→ 价值：**这是搜索/规划路线现成的高性能实验台**（详见 ext-clashroyaleenv.md）。

**FirstLight 系**：需要用户自备 Null's Royale APK + MuMu Player（Android 12/root/ARM64）+ JDK17/NDK/SDK 才能构建 probe；仓库不含游戏二进制。本轮连源码都没克隆全（TLS 失败）。→ **本机零可跑路径**，只能作为「保真度上限」的阅读对象。

**daybreak-cr**：克隆和依赖安装成功，但测试套件 import resource / fcntl（POSIX-only），Windows 上 pytest 收集即失败；WSL 侧因 apt 代理失效未跑成。→ 解除只需在 WSL 里装 numpy/pytest/torch（10–30 分钟）。

### 2.3 视觉/自动化组

**KataCR**：代码与论文最有价值，但依赖锁定在 CUDA 11.8 时代（jax 0.4.26、paddlepaddle-gpu 2.6.1、torch 2.2.2），在 Python 3.13 上**没有任何可装 wheel**；权重可下但 Drive 链路不稳。→ 要复现必须单独建 py3.10/3.11 环境 + CUDA 11.8，工作量大。

**ClashGPT**：仓库无权重（全在 Drive），但 7 个核心模块（actions/observation/reward/tracker 等）在 py3.13 无模拟器时可导入；**用合成数据验证了 49 维动作掩码逻辑**（圣水 10 → 21 个合法动作；圣水 4.9 → 仅 WAIT）。→ 价值：它的 action mask 与 obs 构造逻辑可以直接对照我们的实现。

**py-clash-bot**：本机离线可验证度最高——用 uv 拉 Python 3.12 建 venv 后 **168 passed / 1 skipped / 15 deselected（21 s）**。→ 价值：工程可靠性（重试、状态校验、多模拟器适配）的样板；端到端仍需 ADB + 模拟器。

**BuildABot**：PyPI 1.2.0 安装导入成功；自带 unit.onnx 在 CPU 上推理返回空字典（正常，输入是空白帧）；RandomBot 实例化时因缺 ADB 抛 FileNotFoundError。→ 价值：一份可离线跑的单位识别 ONNX 模型 + bot 框架。

## 3. 可直接用于后续分析的资产

| 资产 | 来源 | 用途 |
|---|---|---|
| **3.45 ms/局 的 C++ 引擎 + 2.19 µs 快照** | ClashRoyaleAi（WSL 已构建） | 大规模自对战、determinized MCTS、反事实复盘 |
| **12.67M 卡组专家策略权重** | RoyaleFish models/ | baseline 对手、蒸馏教师、风格对比 |
| ClashAI 的 obs 契约 / 奖励 / ghost pool | ClashAI pipeline/ | 设计参考 |
| 49 维动作掩码实现 | ClashGPT actions.py | 对照实现 |
| 单位识别 ONNX + bot 框架 | BuildABot | 视觉侧最小可用组件 |
| 168 个离线单测 | py-clash-bot | 工程可靠性参考 |
| C++ 快照/搜索设计 | ClashRoyaleAi 源码 | 搜索路线的参考实现 |

## 4. 要端到端跑通，环境还差什么

| 目标 | 还差 | 成本 |
|---|---|---|
| ClashAI 完整训练 | 作者未发布的 checkpoint/ghost pool | 无法自力解决；可用自研策略替代 |
| RoyaleFish 完整评测 | V4 native_runner（Windows+MuMu+APK）+ CUDA | 半天~1 天 + 硬件 |
| FirstLight 系 | APK + MuMu + Android 工具链 + 8 GPU | 数天，且合规高风险 |
| KataCR | Python 3.10/3.11 + CUDA 11.8 + JAX/Paddle 旧版 + 88 MB 权重 | 半天~1 天 |
| ClashRoyaleAi | pybind11/Catch2 本地依赖（已在攻） | 10–40 分钟 |
| py-clash-bot / BuildABot / ClashGPT 端到端 | Android 模拟器 + 游戏客户端 | 1–2 小时装环境 |

## 5. 对后续分析的建议

1. **优先用 RoyaleFish 权重做 baseline**：能在 CPU + RoyaleSim 里跑，说明它可以直接进我们的评测协议（镜像对局 + Wilson 区间），比从零训练一个专家便宜得多。
2. **ClashRoyaleAi 已构建成功**，它的 snapshot（2.19 µs）+ 1-ply 搜索就是「搜索路线」的现成实验台：单个 0.5 s 决策预算可容纳数十万次快照/数万次短 rollout，比 royalesim 的 Python 快照（2.4 ms）快三个数量级。
3. **视觉组只在需要「从录像/截图造数据」时再投入**：KataCR 的生成式数据集脚本可能可以单独复用（不依赖它的训练栈）。
4. **不要试图复现 FirstLight 系**：依赖 APK + 私有服 + 8 GPU，投入产出比最低，读它的设计文档即可。

## 6. 复现方法

所有外部项目克隆在 D:\Projects\_repro\<项目名>，每个项目独立 venv，未污染主仓库。每个文档都记录了完整命令与关键输出，可按文档重跑。
