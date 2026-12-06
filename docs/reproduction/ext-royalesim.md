# RoyaleSim 系第三方项目复现记录（ClashAI / RoyaleFish）

状态：完成（2026-12-06 21:55 收尾；执行机 Windows 11 + CPU-only torch）
复现目录：`D:\Projects\_repro\ClashAI`、`D:\Projects\_repro\RoyaleFish`（均在仓库外，未改动主仓库）
两个项目的第三方代码均**未做任何修改**；所有测试脚本放在 `D:\Projects\_repro\_tmp\`。

## 一句话结论

- **ClashAI**：安装 ✅、导入 ✅、无 checkpoint 的最小执行路径 ✅（RoyaleSim 引擎 + ClashAI 自带 `RoyaleSelfPlayEnv`/`obs_contract` 实际跑通一局到 tick 600 并产出观测 token）；README 的 `rl_royale --smoke` ❌ 在加载 init checkpoint 时因**仓库不含 checkpoints/datasets** 精确失败，与 README 自述一致。
- **RoyaleFish**：模型权重**真实在仓库里（非 LFS 指针）**，`royalefish12m/load.py` 在 CPU 上成功加载 12.669M 参数模型并完成前向 ✅；`training/rl_env.py` 的**纯 RoyaleSim 自对战跑完整局** ✅（1827 tick，winner=0）；完整「用训练好的模型打 RoyaleSim 联赛」❌ 被 V4 框架的 `native_runner`（需 `NATIVE_RUNTIME`）+ CUDA 阻塞。
- 两个项目都失败在**数据/框架缺失**，不是 Windows/CPU 环境本身；引擎与推理在 Win11 + CPU 均可用。

## 环境（本机）

- Windows 11；Python 3.13.14（`D:\dev\runtimes\python\python.exe`）；torch 2.15.0+cpu；royalesim 0.1.67；royalegym 0.1.35；无 CUDA、无 Android 环境。
- 独立 venv：`D:\Projects\_repro\ClashAI\.venv`（完整可用）；`D:\Projects\_repro\RoyaleFish\.venv`（本次暂停/恢复期间 pip 安装 torch 未完成，最终两个 RoyaleFish 测试用 ClashAI venv 的 torch 执行——这是**跨 venv 借用解释器**的临时办法，已在下方逐条注明；不影响「模型权重 + 纯 RoyaleSim 路径可跑」的结论）。

---

## 项目一：vegetableleaf/ClashAI

**目标**：克隆 → 独立 venv → 装 requirements → 跑 README smoke（`python -m pipeline.rl_royale --config pipeline/rl_royale.yaml --run smoke --smoke`，需 `ROYALE_RUNTIME`）→ 可行再试 `e1_eval`。

**实际执行的命令**

```powershell
git clone --depth 1 https://github.com/vegetableleaf/ClashAI.git D:\Projects\_repro\ClashAI
D:\dev\runtimes\python\python.exe -m venv D:\Projects\_repro\ClashAI\.venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ROYALE_RUNTIME='unpinned-linux'
.venv\Scripts\python.exe -m pipeline.rl_royale --config pipeline/rl_royale.yaml --run smoke --smoke
.venv\Scripts\python.exe -m pipeline.e1_eval --help
# 无 checkpoint 的最小执行路径（脚本在 _tmp，不在仓库内）
$env:PYTHONPATH='D:\Projects\_repro\ClashAI'
.venv\Scripts\python.exe D:\Projects\_repro\_tmp\clashai_min.py
```

**结果**

| 步骤 | 状态 | 说明 |
| --- | --- | --- |
| 克隆 | ✅ | 726 MB（含 .venv） |
| 独立 venv + 装 requirements | ✅ | exit 0；torch 2.15.0、royalesim 0.1.67、royalegym 0.1.35、numpy 2.5.5、PyYAML 6.0.4、msgspec 0.23.0（+ gymnasium 1.4.0 / pettingzoo 1.28.0 传递依赖） |
| 运行时激活（`ROYALE_RUNTIME=unpinned-linux`） | ✅ | 打印 runtime stamp；`unpinned-linux` 走 `sysconfig purelib` 并跳过 manifest 字节/版本校验，因此本机已装的 0.1.67/0.1.35 被接受，且 `RustEngine.card_table_stamp()` 成功 |
| `pipeline.rl_royale --smoke` | ❌ 阻塞 | 加载 init checkpoint 时 FileNotFoundError（仓库无数据） |
| `pipeline.e1_eval --help` | ✅ | 完整 eval 栈导入并通过 argparse（退出码因管道截断未单独捕获） |
| 无 checkpoint 最小路径 | ✅ | 引擎 reset / 12 次合法出牌 / advance 到 tick 600；`obs.load_deck('icebow')` + `obs.from_engine(...)` + `obs.to_tokens(...)` 全部成功 |

**证据（关键输出原文）**

runtime 激活（截断）：

```text
[rl] runtime {"card_table": {"cards_json_fnv1a64": "a5c441c975c9f527", "cards_vintage": "160635007 client, content 16.635.8 (the 2026-11-03 update)"}, "manifest_sha256": "c4e5838c...", "pins": {"RoyaleGym": "75adf8b3...", "RoyaleSim": "d088f531..."}, "runtime_id": "unpinned-linux", "schema": 1, ...}
[rl] START smoke pid 14288 SMOKE config sha a4b06ef6165e argv ['--config', 'pipeline/rl_royale.yaml', '--run', 'smoke', '--smoke']
[rl] CRASH: FileNotFoundError(2, 'No such file or directory')
```

smoke 的 traceback（尾部）：

```text
  File "D:\Projects\_repro\ClashAI\pipeline\rl_royale.py", line 5794, in main
    L = Learner(cfg, a.run, run_dir, ck_dir, log, a.resume)
  File "...\pipeline\rl_royale.py", line 4325, in __init__
    ick = torch.load(self.init_path, map_location="cpu")
FileNotFoundError: [Errno 2] No such file or directory: 'D:\Projects\_repro\ClashAI\icebow\data\pipeline\s1_icebow_v6aug_s1.pt'
SMOKE FAIL: FileNotFoundError(2, 'No such file or directory')
EXIT_SMOKE=1
```

无 checkpoint 最小路径：

```text
RESET_OK tick=90 hand0=['Tornado', 'Xbow', 'Skeletons', 'IceWizard']
MATCH_STEPS_OK acts_accepted=12 tick=600 entities=3 public_plays=0
DECK_OK ('tornado', 'tesla_evo', 'ice_wizard') src_dir= D:\Projects\_repro\ClashAI\icebow\src
FROM_ENGINE_OK board_state=BoardState tokens=<class 'tuple'>
CLASHAI_MIN_PATH_DONE
EXIT=0
```

**阻塞点与解除条件**

- smoke 需要的 `init` / `pool` / `proagree_data` 在 `pipeline/rl_royale.yaml` 中写死为仓库内相对路径，而仓库**完全没有 `icebow/data/` 目录**：
  - `init: icebow/data/pipeline/s1_icebow_v6aug_s1.pt`（S1 icebow checkpoint）
  - `pool: icebow/data/ghost_pool/pool_env_v1.jsonl`（ghost 池，启动时校验 sha）
  - `proagree_data: icebow/data/pipeline/s1_dataset.npz`（v3 VAL 行）
- 解除条件：作者未发布这些文件（README 明说 "Checkpoints and datasets are not in this repository"）。要跑 smoke 只有两条路：
  1. 向作者索取/从 RESULTS 对应的发布物取得 checkpoint + pool（外部不可得，**当前无公开下载入口**）；
  2. 自己造一个结构合法的 init checkpoint（需 `pipeline.model_v3.S1Model` + 完整 `rl` dict：beta/kl/optimizer 等，且 pool 与 proagree 仍需数据），工作量中高、且无法验证与原实验一致性。
- 另有次要风险（未触达）：yaml 默认 `actor_device: cuda` / `learner_device: cuda`，smoke 是否覆盖为 cpu 未验证；本机无 CUDA 时需要确认 `--smoke` 的 SMOKE 覆盖键。
- `e1_eval` 真正跑评测还缺 `--ckpt` 与 `--pool`（默认 `POOL_V1` 指向同一缺失的 ghost pool），`--policy random` 也仍需 pool 条目。

**对本项目分析的价值**（高）

- 证明 **RoyaleSim 0.1.67 + RoyaleGym 0.1.35 在 Win11/CPU/ Python 3.13 上可被 ClashAI 的完整 obs 契约直接使用**：`RoyaleSelfPlayEnv`（`pipeline/royale_env.py` 的 RustEngine 封装）能建局、出牌、推进，`obs_contract.from_engine / to_tokens` 能把引擎状态转成模型 token。这是「ClashAI 的观测/动作契约」最可复用的一手证据。
- 仓库的 `clashrl` 依赖由 deck yaml 的 `src_dir` 懒加载（`icebow/src` / `hogeq/src`），无需安装成包——复现时不要漏掉 `PYTHONPATH/工作目录`。
- 训练/eval 不可复现是**数据不可得**，不是代码/环境问题：分析时可直接引用其方法学（obs 只含公开信息、opp elixir 由公开事件估计、match-LOO advantage、KL leash 等），但不能引用其数值结果作为本机可验证事实。

---

## 项目二：fabiospalla9-tech/RoyaleFish

**目标**：克隆 → 确认 `models/*.pt` 是否真实权重（还是 LFS 指针）→ 独立 venv 装依赖 → 加载模型并在 RoyaleSim 跑一局自对战/评测（README 声称 "Measured in RoyaleSim"）。

**实际执行的命令**

```powershell
git clone --depth 1 https://github.com/fabiospalla9-tech/RoyaleFish.git D:\Projects\_repro\RoyaleFish
D:\dev\runtimes\python\python.exe -m venv D:\Projects\_repro\RoyaleFish\.venv
# 该 venv 的 pip install torch royalesim royalegym 在暂停点被中断，恢复后未等到完成
# 以下测试实际用 ClashAI venv 的 python（torch 2.15.0+cpu / royalesim 0.1.67）执行：
$env:PYTHONPATH='D:\Projects\_repro\RoyaleFish'
D:\Projects\_repro\ClashAI\.venv\Scripts\python.exe D:\Projects\_repro\_tmp\fish_load2.py
$env:RF_TABLE='client160635007_20261103'; $env:PYTHONPATH='D:\Projects\_repro\RoyaleFish'
D:\Projects\_repro\ClashAI\.venv\Scripts\python.exe D:\Projects\_repro\_tmp\fish_battle.py
```

**结果**

| 步骤 | 状态 | 说明 |
| --- | --- | --- |
| 克隆 | ✅ | 616 MB（weight 文件 + media） |
| 权重真实性 | ✅ | 7 个 `.pt` 为 **51–67 MB 真实张量**（如 `H-minion-giant-28-lightning-v3634.pt` 51,308,312 B；`B-general-v275.pt` 67,638,146 B），**不是 Git LFS 指针** |
| 独立 venv | ⚠️ | 已创建，torch/royalesim 安装被暂停打断，未完成（不影响下列结论，但需补装才算"干净复现"） |
| `royalefish12m/load.py` 加载 | ✅ | 12.669M 参数、`tau=0.3439`，CPU 前向成功 |
| 纯 RoyaleSim 自对战（`training/rl_env.py`） | ✅ | 完整一局：1827 tick、winner=0、tower_hp=[[7728,4858,4858],[0,0,4858]]、183 次决策；`encode()` 输出正常 |
| 训练好的模型 vs 模型/联赛评测 | ❌ 阻塞 | 需要 V4 框架的 `native_runner`（`NATIVE_RUNTIME`）+ CUDA，仓库不含 |
| 仓库内 eval/watch 脚本 | ❌ 不存在 | 只有 `training/league.py` + `league_server.py`（GPU 决策服务器）与 `setup_pool.py`；无独立 CPU 评测脚本 |

**证据（关键输出原文）**

模型加载 + CPU 前向：

```text
LOAD_OK params_M=12.669 tau=0.3439
FORWARD_OK hidden=(1, 33, 384) logits=(1, 8)
POS_HEAD_OK pos_logits=(1, 576)
FISH_LOAD_PATH_DONE
EXIT=0
```

纯 RoyaleSim 自对战（`rl_env.Battle`，Hog 2.6 vs Hog 2.6，随机合法出牌，`RF_TABLE=client160635007_20261103`）：

```text
BATTLE_INIT_OK tick=0 decks=['Fireball', 'Log', 'Cannon', 'IceSpirits', 'HogRider', 'IceGolemite', 'Musketeer', 'Skeletons'] forms=[0, 0, 1, 0, 0, 0, 2, 1]
MATCH_DONE ticks=1827 winner=0 tower_hp=[[7728, 4858, 4858], [0, 0, 4858]] decisions=183
ENCODE_OK E=(64, 11) N=20 G=(13,) H=(5, 2) M=(160, 7)
FISH_SIM_PATH_DONE
```

阻塞点证据（`training/league.py` 第 19 行调 `convert_replay.init_worker()`；后者第 31–39 行）：

```python
def init_worker():
    global royalesim, prepare, SUB, NAME_OF, KEY_TO_ID, resolve, EF
    import royalesim as _r
    from native_runner.royaleapi_replay import prepare_collected_replay, resolve_native_card
    from native_runner.card_specs import build_card_catalog
```

**阻塞点与解除条件**

- 「用训练好的 12.67M 模型在 RoyaleSim 里自对战/评测」的完整路径要三样仓库外的东西：
  1. **V4 框架 `native_runner`**：`training/league.py` worker 在 `convert_replay.init_worker()` 里 `from native_runner... import`，需 `NATIVE_RUNTIME` 指向其目录（NOTICE 指向 FirstLight_CR 项目；本机 `D:\Projects\_repro\FirstLight_CR` 已被其它复现任务克隆，是否含 `native_runner` 未由本任务验证）。工作量：中（取 FirstLight_CR 的 V4 框架并打上 `patches/native_runner_16635.diff`）。
  2. **CUDA GPU**：README/训练 README 明确要求 PyTorch + CUDA；本机只有 CPU torch（12.67M 模型 CPU 推理可行，但 league 批量跑分需要 GPU）。解除：装 CUDA torch，或把 `league_common.act` 的 `float16` 批量改 CPU float32（最小适配，需注明）。
  3. `RF_TABLE=client160635007_20261103`（本机 royalesim 0.1.67 自带该 vintage，已实测可建局）。
- 另一条**低成本可解除路径**（本任务未实施，工作量约 0.5–1 人日）：`training/rl_env.py` 只依赖 numpy+royalesim，且 `conversion/prepare_dataset.py` 的 `encode()` **不依赖 native_runner**。把 `league.py` worker 的决策循环抽出、去掉 `convert_replay.init_worker()`（用 `royalesim.ENTITY_FIELDS` 重建 `EF`），即可在 CPU 上让 `RLB`（NetB+value）对随机/旧模型跑纯 RoyaleSim 评测。注意要复刻 worker 的 20 列 E / 25 维 G / 8 行 H 编码。

**对本项目分析的价值**（高）

- 模型文件**公开且真实**：12.67M 参数可离线加载、CPU 前向，适合做「模型结构/参数量/推理成本」分析，或作为本项目的对照 checkpoint。
- 其「Measured in RoyaleSim」的结论建立在 `rl_env.py`（Hog2.6 自对战奖励 + 完整战斗包装）之上；该文件是**可独立复用**的纯 RoyaleSim 重奖励环境——比其训练 loop 更有分析价值。
- README 自曝的 bug（`set_command_delay_ticks` 在 reset 之后调用 → 延迟无效）值得引用为「仿真器 API 调用顺序坑」的案例。

---

## 复现清单表

| 项目 | 状态 | 用时 | 依赖 | 备注 |
| --- | --- | --- | --- | --- |
| vegetableleaf/ClashAI | ⚠️ 部分（安装/导入/无 ckpt 最小路径 ✅；smoke ❌） | ~15 min | Python 3.13.14、torch 2.15.0+cpu、royalesim 0.1.67、royalegym 0.1.35 | smoke 精确失败于缺 `icebow/data/pipeline/s1_icebow_v6aug_s1.pt`（连带缺 pool/proagree 数据）；观测契约可独立跑 |
| fabiospalla9-tech/RoyaleFish | ⚠️ 部分（权重加载 ✅、纯 RoyaleSim 自对战 ✅；模型联赛评测 ❌） | ~10 min | torch（CPU 可）、numpy、royalesim 0.1.67；完整路径另需 V4 `native_runner` + CUDA + `NATIVE_RUNTIME` | 权重真实非 LFS；本任务用 ClashAI venv 代跑（fish venv 安装未完成） |

## 结束语

**可以直接用于后续分析的结果**

1. 「RoyaleSim 0.1.67 + royalegym 0.1.35 + ClashAI 观测契约」在 Win11/CPU/Py3.13 可用：`RoyaleSelfPlayEnv` 建局/出牌/推进 + `from_engine/to_tokens` 全链路已实跑。
2. ClashAI 的训练/eval **不可复现的原因是数据未发布**（init checkpoint / ghost pool / proagree npz 都缺），代码与依赖本身 OK；引用其方法学时不要引用其数字。
3. RoyaleFish 的 12.67M 权重真实可下、可 CPU 加载（12.669M 参数、tau=0.3439），`training/rl_env.py` 是可独立复用的纯 RoyaleSim 自对战/奖励环境（完整一局 1827 tick 已验证）。
4. RoyaleFish 的完整模型评测被 `native_runner`（FirstLight V4）+ CUDA 卡住；存在一条约 0.5–1 人日的 CPU 适配路径（抽 `league.py` worker + 复用 `prepare_dataset.encode`）。

**必须换环境/换条件才能得到的结果**

- ClashAI `rl_royale` 的 smoke / 训练曲线：必须拿到作者未发布的 checkpoint + ghost pool（否则只能自造，无法对齐原结论）。
- RoyaleFish「训练好的模型在 RoyaleSim 中 77.4% 胜率」类数字：必须补齐 V4 `native_runner` + 打 `patches/native_runner_16635.diff` + CUDA GPU，或完成上述 CPU 最小适配后自测（届时是自测值，不是复现值）。
- 任何与 GPU 吞吐/批量训练速度相关的结论：本机（CPU-only）不可得。

## 附：本任务产物位置

- 第三方仓库：`D:\Projects\_repro\ClashAI`、`D:\Projects\_repro\RoyaleFish`（未修改）
- 测试脚本（仓库外）：`D:\Projects\_repro\_tmp\clashai_min.py`、`fish_load2.py`、`fish_battle.py`
- 完整证据的原始命令/输出均已摘录在上文；主仓库除本文件外未改动。
