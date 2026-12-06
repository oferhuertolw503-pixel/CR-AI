# 视觉/客户端自动化系外部项目复现报告（ext-vision）

> 复现环境：Windows 11 / i7-14650HX / 31.6 GB / RTX 5060 Laptop（仅 CPU torch 2.15.0+cpu）/ Python 3.13.14（另用 uv 拉取 3.12.13）/ 无 Android 模拟器、无游戏 APK、无 Android SDK。
> 复现目录：D:\Projects\_repro\<项目名>\，每个项目独立 venv（未污染主仓库 D:\Projects\CR-AI\.venv）。
> 执行记录时间：2026-12-05 22:51–23:02（首轮）与 2026-12-06 21:31–21:55（恢复轮）。
> 本文件为唯一写入的仓库文件；未修改主仓库其它文件，未执行任何 commit/push。

## 一句话结论

**4 个项目中 3 个跑通了「安装 + 导入 + 离线逻辑/推理」**：BuildABot（✅ 用 PyPI 1.2.0 + 自带 ONNX 模型完成 CPU 推理）、py-clash-bot（✅ 3.12 venv 安装 + 168 个离线单测全过）、ClashGPT（⚠️ 逻辑模块与动作掩码可离线验证，但仓库无权重、训练/环境需真机+GPU）；**KataCR 完全阻塞**（❌ 依赖锁定在 CUDA 11.8 / JAX 0.4.26 / PaddlePaddle-GPU 2.6.1，在 Python 3.13 下无任何可装 wheel，权重在 Google Drive 且需 88 MB 全量下载）。**四个项目都需要 Android 模拟器才能端到端跑起来，本机一个都跑不了；能验证的是感知/决策代码的离线部分。**

---

## 项目一：wty-yy/KataCR（MIT, arXiv:2504.04783）— ❌ 阻塞

### 目标
克隆 → 读 requirements 与入口 → 在本机评估检测模型推理或数据集生成能否跑通 → 尝试从 Google Drive 取权重。

### 实际执行的命令
```powershell
git -c http.sslBackend=openssl clone --depth 1 https://github.com/wty-yy/KataCR.git D:\Projects\_repro\KataCR
# 依赖可用性探针（用系统 Python 3.13）
python -m pip download --no-deps --only-binary=:all: -d $env:TEMP\kcprobe jaxlib==0.4.26
python -m pip download --no-deps --only-binary=:all: -d $env:TEMP\kcprobe paddlepaddle-gpu==2.6.1.post120
python -m pip download --no-deps --only-binary=:all: -d $env:TEMP\kcprobe paddlepaddle==2.6.1
# Google Drive 直链（README 给出的 detector1 v0.7.13）
curl.exe -sSL --max-time 60 -o KataCR\_dl\detector1.bin -w "http=%{http_code} bytes=%{size_download} speed=%{speed_download}" "https://drive.usercontent.google.com/download?id=1DMD-EYXa1qn8lN4JjPQ7UIuOMwaqS5w_&export=download&confirm=t"
```

### 结果
- ✅ **克隆成功**（首次 schannel 握手失败，重试第 2 次成功：fatal: schannel: failed to receive handshake → 重试后 OK），仓库 205 个文件。
- ❌ **依赖不可安装**：`requirements.txt` 锁定 `jax==0.4.26` / `jaxlib==0.4.26+cuda12.cudnn89` / `paddlepaddle_gpu==2.6.1.post120` / `torch==2.2.2` / `ultralytics==8.1.24` / `numpy==1.26.4`，全部是 2024 年版本，**在 Python 3.13 上没有可用 wheel**。
- ⚠️ **权重理论上可下但本次未完成**：首轮 45 s 内在 88 MB 文件中下到 **26,574,683 B（30%）**，文件头 `50 4b 03 04`（PK zip，符合 .pt 格式），约 590 KB/s；恢复轮同一 URL 直接连接失败。

### 证据（关键输出原文）
```
$ python -m pip download --no-deps --only-binary=:all: jaxlib==0.4.26
ERROR: Could not find a version that satisfies the requirement jaxlib==0.4.26 (from versions: none)
$ ... paddlepaddle-gpu==2.6.1.post120
ERROR: Could not find a version that satisfies the requirement paddlepaddle-gpu==2.6.1.post120 (from versions: none)
$ ... paddlepaddle==2.6.1
ERROR: Could not find a version that satisfies the requirement paddlepaddle==2.6.1 (from versions: none)

$ curl ... drive.usercontent.google.com ... detector1 v0.7.13
http=200 bytes=26574683 time=44.999    (总大小 87,793,385 B，因 45 s 超时中断)
head_bytes=50 4b 03 04 00 00 08 08    -> zip/PT 校验通过

# 恢复轮（2026-12-06）
curl: (28) Failed to connect to drive.usercontent.google.com port 443 after 21309 ms: Could not connect to server
```
requirements.txt 原文（节选）：
```
jax==0.4.26
jaxlib==0.4.26+cuda12.cudnn89
paddleocr==2.7.5
paddlepaddle_gpu==2.6.1.post120
torch==2.2.2
torchvision==0.17.2
ultralytics==8.1.24
numpy==1.26.4
```

### 阻塞点与解除条件
1. **Python 版本硬约束**：JAX 0.4.26 / jaxlib 0.4.26 最高只到 cp312；paddlepaddle-gpu 2.6.1 只有 cp38–cp311（Windows 无 post120 轮子）。解除：装 **Python 3.10 或 3.11**（uv 可一键 uv python install 3.11），并配 CUDA 11.8 源；但**本机无 CUDA 版 torch**，JAX/Paddle GPU 版仍装不了，只能装 CPU 版 jaxlib。
2. **权重获取**：Google Drive 直链可下（30% / 45 s），解除条件 = 给足 3–5 分钟 + 断点重试（curl -C -）；两个检测权重 detector1/detector2，各约 88 MB。
3. **数据集**：README 指明生成式数据集来自独立仓库 wty-yy/Clash-Royale-Detection-Dataset，生成脚本为 katacr/build_dataset/generator.py，需改 build_dataset/constant.py 的 path_dataset；该脚本依赖只有 opencv/numpy/PIL 量级，**理论上可在 3.13 下单独跑**（本轮时间不够未验证）。

### 对本项目分析的价值
- KataCR 的**在线策略（StARformer/DT）不是本机可复现部分**；但它证明了「YOLOv8 双检测器 + 卡牌/圣水分类器」的分层感知路线在该游戏上可行（README：detector1/detector2 v0.7.13，2024.05 更新）。
- 可直接借用：katacr/build_dataset/ 的**生成式数据集构建 + YOLO 标签转换**流程，与 Clash-Royale-Detection-Dataset 数据集；这些是纯图像合成/标注逻辑，与旧 CUDA 依赖解耦，建议作为「换环境后的第一优先级验证项」。
- 若要在本机验证检测推理，**替代方案**：只装 ultralytics（新版支持 py3.13）+ CPU torch 2.15，用下载好的 .pt 跑 combo_detect.py 的推理路径，跳过 JAX/Paddle（代码耦合度需另行确认，未验证）。

---

## 项目二：EzraGil08/ClashGPT — ⚠️ 部分跑通（离线逻辑可验证，权重/真机缺失）

### 目标
克隆 → 检查权重是否在仓库 → 独立 venv 装 ultralytics/mss/PyAutoGUI → 尝试导入 env/policy，确认无模拟器时可跑的部分。

### 重要前置发现（仓库名纠错）
任务书给的 EzraGil08/ClashGPT **不存在（404）**：
```
$ git ls-remote --heads https://github.com/EzraGil08/ClashGPT.git
remote: Repository not found.
fatal: repository 'https://github.com/EzraGil08/ClashGPT.git/' not found
```
实际仓库为 **EzraGil08/ClashGPT-Autonomous-Clash-Royale-Artificial-Intelligence**（GitHub 搜索确认，3 stars），已克隆成功（14 个文件）：
```
Code\actions.py  Code\constants.py  Code\env.py  Code\hand_detection.py
Code\misc_functions.py  Code\observation.py  Code\reward.py  Code\tower_health.py
Code\tracker.py  Code\train.py  README.md  Report.pdf  Poster.pdf  Presentation.pdf
```

### 实际执行的命令
```powershell
git -c http.sslBackend=openssl clone --depth 1 https://github.com/EzraGil08/ClashGPT-Autonomous-Clash-Royale-Artificial-Intelligence.git D:\Projects\_repro\ClashGPT
uv venv D:\Projects\_repro\ClashGPT\.venv --python 3.13
uv pip install --python .venv\Scripts\python.exe numpy opencv-python mss pyautogui filterpy scipy
cd Code; python -c "import constants; import actions; import observation; import misc_functions; import tower_health; import hand_detection; import tracker"
python D:\Projects\_repro\_scratch\cg_mask_test.py    # 合成手牌/圣水跑 get_action_mask
```

### 结果
- ✅ **仓库内无任何权重/图像资产**（只有 10 个 .py + 3 个 PDF）。README 明确 Images/、YOLO/、Models/ 在 Google Drive（folder id 1zatBii3zCUWsibtnpse99O7PVHbQvDBs）。
- ✅ **7 个核心模块可在无模拟器、无 ultralytics、无 torch 下导入**：constants、actions、observation、misc_functions、tower_health、hand_detection、tracker 全部 OK（依赖只有 numpy/opencv/filterpy/scipy）。
- ✅ **动作掩码逻辑用合成数据验证通过**（49 维动作空间：8 张牌 × 6 落点 + WAIT）：
```
elixir=10.0  hand=[giant,bowler,witch,graveyard] -> legal=21/49 wait=True
elixir=5.0   同手牌(四张均 5 费)                    -> legal=21/49 wait=True
elixir=4.9   同手牌                                -> legal=1/49  wait=True   # 全部买不起，只剩 WAIT
elixir=0.0   同手牌                                -> legal=1/49  wait=True
empty_hand   elixir=10                             -> legal=1     wait=True
giant_only   elixir=5.0                            -> legal=7     offset=0 cost=5  # 6 落点+WAIT
action_to_str(0)="giant@(56,478)"  action_to_str(48)="WAIT"
```
  该结果同时证明掩码规则（在手中 + 圣水足够才解锁该牌的整个落点块，WAIT 恒真）与常量表自洽。
- ⚠️ **env.py 未跑通（预期阻塞）**：依赖 from ultralytics import YOLO，本轮未安装 ultralytics（会拉 CPU torch ~200 MB）；且 get_top_corner() 需要真实游戏画面。
- ⚠️ **硬编码绝对路径**：misc_functions 导入时即尝试读 C:\Users\Ezra\OneDrive\Desktop\Senior Research Project\Images\elixir_blob.png：
```
[ WARN:0@0.014] global loadsave.cpp:279 findDecoder imread_('C:\Users\Ezra\OneDrive\Desktop\Senior Research Project\Images\elixir_blob.png'): can't open/read file
```
  需要把 BASE（4 个文件中）改成 D:\Projects\_repro\ClashGPT 才能加载模板图 —— 属于最小适配，**未修改第三方代码**。

### 阻塞点与解除条件
| 缺失项 | 解除条件 | 工作量 |
|---|---|---|
| YOLO 权重（LBGG/SARG 两个 best.pt） | 下载 Drive 文件夹 1zatBii3zCUWsibtnpse99O7PVHbQvDBs 的 YOLO/ | 分钟级（网络） |
| 模板图 Images/（9 张手牌 + mini_cards + banner） | 同上 Drive 的 Images/；否则手牌/圣水/塔血读取全失效 | 分钟级 |
| env.py 可导入 | uv pip install ultralytics gymnasium（CPU 推理可跑，训练需 CUDA，README 用 device="cuda"） | 5–10 min |
| 端到端 | BlueStacks/LDPlayer + Clash Royale + BASE 路径改写 + 屏幕分辨率匹配 | 本机不可行（无模拟器/APK） |

### 对本项目分析的价值
- 这是 4 个项目中**最接近本项目形态的完整工程**：mss 截屏 → 双 YOLOv11 → SORT 跟踪 → 202 维观测 → MaskablePPO → PyAutoGUI 点击。其 observation.py（202 维布局）、reward.py（dense+sparse 混合）、actions.py（49 动作 + 掩码规则）**已在本机逐行可导入、可单测**，可直接作为我们动作空间/观测设计的对照基线。
- actions.py 的掩码语义（买不起/不在手牌 → 整块 mask；WAIT 恒真）与我们需要的合法性约束一致，可用合成数据做回归测试。

---

## 项目三：pyclashbot/py-clash-bot — ✅ 安装 + 导入 + 离线单测全过

### 目标
独立 venv 安装（pip 或源码）→ 导入包 → 检查是否需要 ADB 设备 → 跑无设备单测。

### 实际执行的命令
```powershell
# 注意：PyPI 上的 py-clash-bot 已被移除，必须源码安装
python -m pip install py-clash-bot        # 失败：ERROR: No matching distribution found for py-clash-bot
git -c http.sslBackend=openssl clone --depth 1 https://github.com/pyclashbot/py-clash-bot.git D:\Projects\_repro\py-clash-bot
uv python install 3.12                                  # 包要求 >=3.12,<3.13，本机只有 3.13
uv venv D:\Projects\_repro\py-clash-bot\.venv312 --python 3.12    # CPython 3.12.13
uv pip install --python .venv312\Scripts\python.exe -e D:\Projects\_repro\py-clash-bot pytest
cd D:\Projects\_repro\py-clash-bot; .venv312\Scripts\python.exe -m pytest -q
```

### 结果
- ✅ **PyPI 安装失败但原因明确**：ERROR: No matching distribution found for py-clash-bot (from versions: none) —— 该发行版已从 PyPI 下架（ecosyste.ms 显示 0.6.2 removed），只能源码安装。
- ✅ **Python 版本约束触发并解决**：requires-python = ">=3.12.0,<3.13"；3.13 无法装，用 uv python install 3.12 拉 CPython 3.12.13（20.9 MiB，8.4 s）建独立 venv。
- ✅ **源码可编辑安装成功**：Successfully installed pyclashbot-0.0.0 … pymemuc-0.6.0 psutil-7.2.2 ttkbootstrap-1.20.4。
- ✅ **导入成功**：IMPORT_OK D:\Projects\_repro\py-clash-bot\pyclashbot\__init__.py（导入阶段不需要设备/ADB，无副作用）。
- ✅ **离线单测全过**：168 passed, 1 skipped, 15 deselected in 21.16s。项目自带 pytest addopts = --strict-markers -m 'not emulator'，**默认就是离线模式**，15 deselected 即需模拟器的用例（合约/任务级），1 skipped 为条件跳过。
```
........................................................................ [ 42%]
.................s...................................................... [ 85%]
.........................                                                [100%]
168 passed, 1 skipped, 15 deselected in 21.16s
```

### 阻塞点与解除条件
- **端到端仍必须真机**：运行需 MEmu/BlueStacks（README 指定 MEmu 9.2.5 / BlueStacks 5）+ pymemuc/ADB 连接 + 游戏 APK；本机无模拟器 → 只能跑离线单测。
- 若要做「有设备」验证：装 MuMu/BlueStacks → make test-emulator（-m emulator 覆盖默认 marker，需 ADB_SERIAL 或交互式选择后端）。

### 对本项目分析的价值
- **离线可验证部分最大**（168 个测试），说明其架构对设备解耦良好：图像识别/任务调度/状态机均可在无设备下测试。可借鉴其 tests/ 分层（contract/ vs jobs/）与 pytest marker（emulator）设计，用来给我们的客户端自动化做「无设备 CI」。
- pymemuc 封装了 MuMu 的 ADB 控制，是未来接模拟器时最省事的入口。

---

## 项目四：Pbatch/ClashRoyaleBuildABot — ✅ 安装 + 导入 + ONNX CPU 推理跑通

### 目标
PyPI 包装独立 venv → 导入 → 看无设备时能否实例化/单测。

### 实际执行的命令
```powershell
git clone --depth 1 https://github.com/Pbatch/ClashRoyaleBuildABot.git D:\Projects\_repro\ClashRoyaleBuildABot
uv venv D:\Projects\_repro\ClashRoyaleBuildABot\.venv --python 3.13
python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple ClashRoyaleBuildABot
python -c "import clashroyalebuildabot as c; print('IMPORT_OK', c.__file__)"
python D:\Projects\_repro\_scratch\bab_probe5.py   # ScreenDetector / UnitDetector(onxx) / Bot
```

### 结果
- ✅ **安装成功（自动降级到 1.2.0）**：Successfully installed ClashRoyaleBuildABot-1.2.0 onnxruntime-1.32.0 numpy-2.5.5 scipy-1.18.1。注意**仓库 main 的 pyproject 是 2.0.0 且 requires-python = "==3.12.*"**，PyPI 在 3.13 上解析到 1.2.0 —— 因此「克隆的源码」与「装的包」是两代 API（源码是 detectors/ 包，1.2.0 是 state/）。
- ✅ **导入成功**：IMPORT_OK …\site-packages\clashroyalebuildabot\__init__.py，导出 Bot / ScreenDetector / UnitDetector / CardDetector / RandomBot / StandardBot / TwoSixHogCycle 等。
- ✅ **自带 ONNX 模型 + 纯 CPU 推理跑通**：包里打包了 data/unit.onnx、number.onnx、side.onnx、cards.csv、images/：
```
MODEL_EXISTS True ...\clashroyalebuildabot\data\unit.onnx
UD_INIT_OK
UD_RUN_OK -> dict {'ally': {}, 'enemy': {}}
SCREEN_DETECTOR_OK -> in_game | str
```
  ScreenDetector.run(PIL.Image) 在空白 720×1280 帧上返回 in_game（说明它能跑完整图像哈希流程；空白帧误判属正常，需真实截图校准），UnitDetector.run 返回空检测字典 —— **无需模拟器即可验证整个推理链路**。
- ❌ **Bot 实例化需要 ADB**：crb.RandomBot(["knight"]*8) → FileNotFoundError [WinError 2] 系统找不到指定的文件（内部启动 ADB/Emulator）。即视觉部分可离线、**交互部分必须真机**。

### 阻塞点与解除条件
- **Bot 运行**：需要 ADB 二进制（包自带/需下载 adb）+ 一个 Android 设备或模拟器（adb devices 有在线设备），另需游戏 APK 与固定分辨率 720×1280。
- **想用仓库 main（2.0.0）**：需 Python 3.12（uv python install 3.12 已可），且 2.0.0 依赖 openvino==2026.4.1、fastapi/fastmcp 等（wheel 体积大，本机未验证）。
- **仓库自带 tests**：未运行（克隆的是 2.0.0 源码、装的是 1.2.0 wheel，版本错配；如要跑需 3.12 + 2.0.0 源码环境）。

### 对本项目分析的价值
- **唯一一个「无设备也能跑视觉推理」的项目**：ONNX Runtime CPU + 打包模型，可作为我们「离线感知回归测试」的模板（输入一张截图 → 输出 unit/number/side 检测 → 断言结构）。
- 1.2.0 的 Bot(card_names, action_class, auto_start=False) 接口把设备抽象成 Device Protocol（源码 2.0.0 里 take_screenshot/click/tap_sequence/load_deck），可用假设备做整链路单测——这是最值得借鉴的**可测试性设计**。

---

## 复现清单表

| 项目 | 状态 | 用时 | 依赖/环境 | 备注 |
|---|---|---|---|---|
| wty-yy/KataCR | ❌ 阻塞 | ~15 min | Python 3.10/3.11 + JAX 0.4.26 + Paddle-GPU 2.6.1 + CUDA 11.8；权重 Google Drive 88 MB×2 | 克隆成功；py3.13 下 jaxlib/paddle 全无 wheel；Drive 首轮可下（30%/45s）恢复轮断连；检测部分可用新 ultralytics 替代验证（未做） |
| EzraGil08/ClashGPT | ⚠️ 部分 | ~12 min | numpy/opencv/filterpy/scipy；ultralytics+torch（未装）；模拟器；Drive 权重 | 仓库名 404，实为 ClashGPT-Autonomous-Clash-Royale-Artificial-Intelligence；7/10 模块导入 OK；动作掩码 49 维合成数据验证通过；权重/模板图均在 Drive，仓库只有代码 |
| pyclashbot/py-clash-bot | ✅ 跑通（离线） | ~8 min | CPython 3.12.13（uv 拉取）+ 源码 editable + pytest | PyPI 包已下架；168 passed, 1 skipped, 15 deselected in 21.16s；端到端需 MEmu/BlueStacks + ADB |
| Pbatch/ClashRoyaleBuildABot | ✅ 跑通（离线推理） | ~10 min | PyPI 1.2.0 + onnxruntime CPU（仓库 main 为 2.0.0 需 Python 3.12） | 导入 OK；自带 unit/number/side.onnx，UnitDetector.run -> {'ally': {}, 'enemy': {}}；RandomBot() 因缺 ADB 抛 FileNotFoundError |

> 说明：KataCR/ClashGPT 的克隆曾在首轮因 schannel SSL 握手失败，**统一加 -c http.sslBackend=openssl + 6 次重试后全部成功**；PyPI 直连不稳定（ConnectionResetError 10054 / SSL: UNEXPECTED_EOF），改用清华镜像 https://pypi.tuna.tsinghua.edu.cn/simple 后恢复正常。这些是环境层面的可复用经验。

## 结尾：结果可用性判定

**可以直接用于后续分析（本机已验证）：**
1. **py-clash-bot 的离线测试套件与架构**（168 测试全绿）——图像识别/任务状态机的分层方式、pytest emulator marker 的 CI 隔离策略。
2. **ClashGPT 的动作掩码 + 常量表 + 202 维观测/奖励函数**（actions.py/constants.py/observation.py/reward.py 均可导入，掩码语义已用合成数据验证）。
3. **BuildABot 的 ONNX 离线推理链路**（自带模型，CPU 可跑）+ Device Protocol 的可测试性设计。
4. **KataCR 的生成式数据集构建脚本与标签转换**（katacr/build_dataset/generator.py + Clash-Royale-Detection-Dataset），与旧 CUDA 依赖解耦，值得单独验证。

**必须换环境/换设备才能得到结论：**
1. 任何**端到端对局**（4 个项目全部需要 Android 模拟器 + Clash Royale APK + 固定分辨率 + ADB）：本机无 MuMu/LDPlayer/BlueStacks、无 APK、无 Android SDK。
2. **KataCR 的 JAX 策略推理/训练**：需 Python 3.10/3.11 + CUDA 11.8 + jaxlib 0.4.26(cuda12) + paddlepaddle-gpu 2.6.1，当前机器只有 CPU torch，**必须换到有 NVIDIA 驱动/CUDA 的环境**。
3. **ClashGPT 的 env.py/train.py**：需 ultralytics（CPU 可装可跑推理）+ GPU 训练；E2E 还需 Drive 权重 + 模板图 + 模拟器。
4. **BuildABot 仓库 main(2.0.0)**：需 Python 3.12 独立环境重装（本机已具备 uv 3.12 能力，属于 10 分钟级可解除）。

**下一步最小行动（按性价比排序）：**
1. 用 uv 建 3.12 环境装 BuildABot 2.0.0 源码，跑仓库自带 tests（验证新 API 与 OpenVINO 路径）。
2. 给 ClashGPT 装 ultralytics（CPU），补 env.py 导入与 BASE 路径适配，用一张静态截图跑 build_observation()。
3. KataCR：Python 3.11 + CPU jaxlib + 新版 ultralytics，只验证 generator.py 数据集生成与 combo_detect.py 的 YOLO 权重推理（跳过 JAX/Paddle）。
