
# 原生引擎 / 真机系项目复现评估（ClashRoyaleEnv / FirstLight 系 / daybreak-cr）

> 复现日期：2026-12-05 晚 ~ 2026-12-06 22:00（中途被暂停一次后恢复；本文件以恢复后的第二轮复现为准）
> 机器：Windows 11 / i7-14650HX（16C24T）/ 31.6GB RAM / RTX 5060 Laptop（仅 CPU torch 2.15.0）
> 纪律：不修改主仓库已有文件；第三方仓库克隆到 D:\Projects\_repro\<项目名>\；不 commit。
> 本文所有结论均附「命令 → 关键输出」证据；没跑通的部分明确标注为阻塞，不冒充通过。

## 一句话结论

**本机 Windows 原生 C++ 工具链为 0（无 MSVC、无 Windows SDK、无 CMake、无 clang/g++），ClashRoyaleAi 的 Windows 构建路径直接不可用；改走 WSL2（Ubuntu 24.04，g++ 13.3 + 已装 cmake 3.28 + ninja）后克隆成功、CMake 配置可以启动，但卡在 pybind11 的 GitHub FetchContent 拉取（本网络到 GitHub 的 443 端口不稳定/被阻断），因此引擎未编译、715 测试与 10ms/局、snapshot 6.9µs 均未复现。FirstLight 系两个仓库克隆持续 TLS 失败，只拿到 README + checkpoints 残片，源码目录为空；且其原生引擎必须用用户自备 Null's Royale APK + MuMu Android 12 + JDK/NDK/SDK 构建 probe，本机零可跑路径。daybreak-cr 克隆成功、Windows venv + numpy + torch CPU 安装成功，但其测试套件依赖 POSIX 模块 resource / fcntl，在 Windows 上 pytest 收集阶段即失败（Linux-only），WSL 侧因 apt/PyPI 出站问题未完成依赖安装，未拿到通过率。**

| 项目 | 状态 | 卡在哪 | 解除条件 | 工作量估计 |
|---|---|---|---|---|
| itzik123/ClashRoyaleAi | ❌ 阻塞（依赖拉取阶段） | Windows 无工具链；WSL 下 pybind11 FetchContent 从 GitHub 拉不下来 | 装 pybind11（apt/离线）+ Catch2，或 GitHub 恢复稳定 | 10~40 分钟 |
| Jaasssoooonnnnn/FirstLight_CR | ❌ 阻塞（仓库不完整 + 需 APK 注入链） | 克隆只得到残片；源码目录缺失；需 Null's Royale APK + MuMu + NDK/SDK/JDK | 完整克隆 + 用户自备 APK + Android 工具链（合规高风险） | 半天~1 天 |
| Jaasssoooonnnnn/FirstLight-Zero | ❌ 阻塞（同上） | 源码未拿到；native_runner 同样是「从 FirstLight CR 裁剪、需真引擎」 | 完整克隆 + 已构建的 native engine | 2~4 小时（有引擎后） |
| jason-xii/daybreak-cr | ⚠️ 部分（Windows 不可跑，Linux 待验证） | 测试依赖 POSIX resource/fcntl；WSL 装依赖时网络受阻 | WSL/Linux 装 numpy+pytest+torch 后跑 tests/ | 10~30 分钟 |

---

## 0. 复现环境基线

### 0.1 Windows 编译器与构建工具探测（全缺）

~~~powershell
where.exe cl
vswhere -all -products * -format json
Get-Command cmake, ninja, git, clang, clang-cl, g++
Test-Path "C:\Program Files (x86)\Windows Kits\10"
~~~

关键输出（原文）：

~~~text
=== where.exe cl ===
INFO: Could not find files for the given pattern(s).
=== vswhere ===
[]
=== VS dirs ===
C:\Program Files\Microsoft Visual Studio MISSING
C:\Program Files (x86)\Microsoft Visual Studio
   \-- Installer          # 只有 VS Installer 本体，没有任何 VS 产品实例
=== cmake/ninja/git/clang ===
cmake NOT FOUND
ninja NOT FOUND
git -> D:\dev\tools\git\bin\git.exe
clang NOT FOUND
clang-cl NOT FOUND
g++ NOT FOUND
=== Win SDK ===
Windows Kits MISSING
=== versions ===
git version 2.55.0.windows.3
Python 3.13.14
~~~

结论：**Windows 原生 C++ 构建从零开始**。README 要求的 VS2022 + Desktop development with C++ + Python 3.11 全部缺失，Windows SDK 也没有。

### 0.2 WSL2 是本机唯一的 C++ 编译资源

~~~powershell
wsl.exe -l -v
wsl.exe --exec bash -lc "uname -a; which g++ cmake python3; g++ --version | head -1; cmake --version | head -1"
wsl.exe --exec bash -lc "sudo apt-get install -y cmake ninja-build"
~~~

关键输出：

~~~text
  NAME            STATE    VERSION
* Ubuntu-24.04    Stopped  2
Linux LAPTOP-8C8PH934 6.6.87.2-microsoft-standard-WSL2 ... x86_64 x86_64
/usr/bin/g++    /usr/bin/python3
g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0
cmake version 3.28.3
/usr/bin/ninja
~~~

### 0.3 网络事实（决定所有阻塞）——本轮已定位具体原因

- WSL 里存在一个**指向不存在的代理**的 apt 配置，导致 apt/pip 全部失败：
  ~~~text
  /etc/apt/apt.conf.d/90clashproxy: Acquire::http::Proxy "http://127.0.0.1:7890";
  E: Failed to fetch http://mirrors.aliyun.com/ubuntu/.../python3-pytest_7.4.4-1_all.deb
     Unable to connect to 127.0.0.1:7890: ...
  ~~~
- 不走代理时，WSL 内访问 PyPI 正常（curl 返回 HTTP/2 200），但访问 GitHub 443 失败：
  ~~~text
  env -u http_proxy -u https_proxy git ls-remote https://github.com/pybind/pybind11.git
  fatal: unable to access 'https://github.com/pybind/pybind11.git/':
  Failed to connect to github.com port 443 after 54 ms: Couldn't connect to server
  ~~~
- Windows 侧：ProxyEnable = 0，127.0.0.1:7890/7897/1080/10808 均无监听；Windows git 走 schannel 访问 GitHub 也是
  schannel: failed to receive handshake, SSL/TLS connection failed。
- 结论：**GitHub（HTTPS 443）从本机两条路径（Windows / WSL）都不稳定或被阻断；PyPI 可用。** 这是 ClashRoyaleAi FetchContent 与 FirstLight 克隆失败的直接原因。

---

## 1. 项目一：itzik123/ClashRoyaleAi（ClashRoyaleEnv）

仓库：https://github.com/itzik123/ClashRoyaleAi （MIT；C++17 header-only + pybind11；README 称 715 个 Catch2 测试、10 tick/s、13,977 维观测、1-ply 搜索）

### 1.1 目标

构建 C++ 引擎与 Python 扩展，跑 715 个 Catch2 测试，并验证宣称的「一局约 10ms / snapshot 7~20µs」。

### 1.2 实际执行

**① 克隆：Windows git 失败 → WSL git 成功**

~~~text
D:\dev\tools\git\bin\git.exe clone --depth 1 https://github.com/itzik123/ClashRoyaleAi
fatal: unable to access 'https://github.com/itzik123/ClashRoyaleAi/':
schannel: failed to receive handshake, SSL/TLS connection failed
-> EXIT 128

wsl git clone --depth 1 https://github.com/itzik123/ClashRoyaleAi.git
Cloning into 'ClashRoyaleAi'... Updating files: 100% (864/864), done.
-> EXIT 0
~~~

落盘：D:\Projects\_repro\ClashRoyaleAi（98.3MB，含 .git；864 个文件）。

**② Windows 原生构建：不尝试，工具链全缺（见 0.1）**

**③ WSL 构建尝试（含 1 处最小适配）**

~~~bash
# drvfs 上直接建 venv 极慢（曾 6 分钟卡在 ensurepip），先拷到 WSL 原生文件系统
(cd /mnt/d/Projects/_repro/ClashRoyaleAi && tar cf - --exclude=.git --exclude=.venv --exclude=build .) | tar xf - -C /tmp/crsrc
# 最小适配（已在文档注明）：CMakeLists.txt 的 FetchContent(pybind11 v2.11.1) 改为「优先 find_package(pybind11)」
#   原因：GitHub 拉不下来，尝试用系统 pybind11 绕过；仅此一处，引擎代码一行未动
sudo apt-get install -y python3-dev pybind11-dev      # APT=100（apt 代理失效，失败）
cmake -S /tmp/crsrc -B /tmp/crb -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING_CLASHROYALE=OFF
cmake --build /tmp/crb --target clash_royale_env --parallel 8
~~~

结果：**CMake 配置完成编译器识别后停住，没有任何 .so 产物**（FetchContent 的 pybind11 git clone 挂起）。

~~~text
=== /tmp/cr_cfg.log 末尾 ===
-- Detecting CXX compile features - done
-- Check for working CXX compiler: /usr/bin/c++ - skipped
# ...之后无进展
=== /tmp/cr_build.log ===
（空）
=== ls /tmp/crb/*.so ===
（无文件）
~~~

判定：**❌ 阻塞在依赖拉取**。没有进入编译/测试，因此：715 个 Catch2 测试**未跑**；「10ms/局」「snapshot 6.9µs」**未复现**；连 import clash_royale_env 冒烟都没到。

### 1.3 阻塞点与解除条件

| 阻塞 | 解除方式 | 估计 |
|---|---|---|
| Windows 无 VS2022 / Windows SDK / CMake | 安装 VS2022（或 Build Tools），勾选「使用 C++ 的桌面开发」+ Windows SDK + CMake；README 明确要求 **Python 3.11**（3.13 ABI 不匹配） | 2~4GB 下载，40~90 分钟 |
| WSL 缺 pybind11（apt 因代理失效 exit 100） | 先修 apt 代理（删掉 /etc/apt/apt.conf.d/90clashproxy，或指向可用代理）→ sudo apt-get update && sudo apt-get install -y python3-dev pybind11-dev；CMakeLists 已改为优先 find_package | 5~15 分钟 |
| Catch2 v3.7.1 同样走 FetchContent | Ubuntu 24.04 的 catch2 是 v2（接口不兼容）；建议离线 tarball + FETCHCONTENT_SOURCE_DIR_CATCH2，或等 GitHub 恢复 | 10~20 分钟 |
| Python 版本 | Windows 需 3.11；Linux/WSL 下 python3.12 应可用（README 的 3.11 是 Windows ABI 约束） | 0~10 分钟 |

### 1.4 源码级设计验证（构建未通过，但可核对的关键事实）

| 宣称 | 源码证据 | 结论 |
|---|---|---|
| 10 tick/s | tools/benchmark/bench_engine.py 中 TICKS_PER_SECOND = 10；README 与 docs/RESEARCH.md 一致 | ✅ 与代码一致 |
| 观测 13,977 维 | README Features 明写 13,977-float observation；bench 脚本对 13,977 floats 做哈希/转换 | ✅ 文档与 bench 一致 |
| snapshot 7~20µs（用户口径 0.033ms=33µs 是旧数据） | docs/RESEARCH.md Table 2.6：snapshot() at tick 600 = 6.9µs（2026-08-11 首版 33µs）；fork 与父局 40 决策 bit-identical；fork 走 300 ticks 父局不变 | ⚠️ 有实测表，本机**未复现** |
| 一局约 10ms | Table 2.6：fast step 4.85µs/tick、full step 5.63µs/tick；bench 协议 20 seeds × 7 reps，取 per-match min 的中位数 | ⚠️ 待本机复现（harness 已就绪） |
| 715 Catch2 测试 | CMakeLists.txt: file(GLOB tests/entities/*.cpp tests/core/*.cpp) + catch2 v3.7.1；README 说健康时恰好 1 个 [!shouldfail] | ⚠️ 未构建未跑 |

复现命令（依赖就绪后可直接执行，无需改引擎代码）：

~~~bash
# Linux / WSL
python3 -m venv .venv && . .venv/bin/activate
pip install .                                        # scikit-build-core 自动拉 pybind11/CMake/Ninja
python -c "import python_ai, clash_royale_env"       # 冒烟
python tools/benchmark/bench_engine.py --seeds 20 --reps 7 --json bench.json
# C++ 测试
cmake -S . -B build_test -DCMAKE_BUILD_TYPE=Release
cmake --build build_test --target ClashRoyaleTests --parallel 4
./build_test/ClashRoyaleTests
~~~

### 1.5 对本项目分析的价值

- **高**：这是「可 fork 的确定性引擎」路线最完整的开源实现（132 卡 / 41 进化 / 10 tick/s / snapshot 搜索 / PPO / 感知桥）。snapshot 成本（6.9µs）直接决定 1-ply 搜索、teacher rollout、paired A/B 能否落地，可作本项目性能预算的基准数字。
- 即使本机没构建成功，benchmark 脚本（tools/benchmark/bench_engine.py）与 docs/RESEARCH.md Table 2.6 的**完整方法论**可以原样搬来做本项目的引擎成本评估。
- 工程风险：Windows 上强绑定 MSVC + Python 3.11；长跑训练建议 Linux 服务器。

---

## 2. 项目二：FirstLight 系（Jaasssoooonnnnn/FirstLight_CR 与 FirstLight-Zero）

仓库：https://github.com/Jaasssoooonnnnn/FirstLight_CR 、https://github.com/Jaasssoooonnnnn/FirstLight-Zero （Apache-2.0）

### 2.1 目标

判定「不做 APK 注入时，FirstLight 哪些部分是纯 Python 可运行的」（replay viewer / tools / 校验脚本 / policy service 接口），并确认 FirstLight-Zero 的 native_runner 是否同样需要真引擎。

### 2.2 实际执行与结果

**① 克隆：全部失败（两种 TLS 栈都挂）**

~~~text
# Windows git
fatal: unable to access 'https://github.com/Jaasssoooonnnnn/FirstLight_CR/':
schannel: failed to receive handshake, SSL/TLS connection failed          -> EXIT 128

# WSL git（重试 3 次）
fatal: unable to access 'https://github.com/Jaasssoooonnnnn/FirstLight-Zero.git/':
gnutls_handshake() failed: The TLS connection was non-properly terminated. -> 重试 1/2/3 全失败

# codeload tarball 兜底（HTTP 200 但流被截断）
curl -sL -m 240 -o /tmp/FirstLight_CR.tgz https://codeload.github.com/.../tar.gz/refs/heads/main
tar tzf /tmp/FirstLight_CR.tgz
gzip: stdin: unexpected end of file
tar: Unexpected EOF in archive
-> extract=2
~~~

**② 残片内容（已落盘 D:\Projects\_repro\）**

| 目录 | 大小 | 实际拿到 | 缺失 |
|---|---|---|---|
| FirstLight_CR | 171.7 MB | README.md / README.zh-CN.md / LICENSE / NOTICE / .github / checkpoints/（hog26-specialist1.pt 48.4MB、specialist2、checkpoint-step-*.pt、IL/General/2_6hog_expert 目录） | **全部源码**：native_runner/、probe/、firstlight_cr/、tools/、docs/、requirements.txt |
| FirstLight-Zero | 49.1 MB | README.md / README.zh-CN.md / LICENSE / NOTICE / checkpoints/（v50~v1500，每个约 4.7MB） | **全部源码**：firstlight_zero/、native_runner/、tests/、requirements.txt、engines.example.json |

（README 是单独用 raw.githubusercontent.com 取到的，HTTP 200；但两个仓库的源码树一律拿不到。）

**③ 用已有材料判定「纯 Python 可跑部分」**

FirstLight_CR/README.md（已取到）：
- 特性：Native battle environment（headless + rendered）、Imitation learning、PPO self-play、Match/replay interface；「The probe, APK build tools, battle environment, and training code are included」。
- 122 卡、5 个 checkpoint、252,238 条 replay（HuggingFace VanguardX101/IL_Replay）。

FirstLight_CR/build_offline_engine.ps1（已落盘，可读）——唯一构建入口，硬依赖 APK 与 Android 工具链：

~~~powershell
. (Join-Path $PSScriptRoot "native_runner/local_config.ps1")
$InputApk   = Get-LocalSetting "CR_INPUT_APK"        # 用户自备 Null's Royale APK
$java       = Get-LocalSetting "CR_JAVA"             # JDK
$buildTools = Get-LocalSetting "CR_BUILD_TOOLS"      # Android SDK build-tools
$keytool    = Get-LocalSetting "CR_KEYTOOL"
$ndk        = Get-LocalSetting "CR_NDK_ROOT"         # Android NDK
foreach ($required in @($InputApk, $java, $buildTools, $keytool, $ndk)) {
    if (-not $required -or -not (Test-Path -LiteralPath $required)) {
        throw "Missing build input/tool: '$required'. Configure .env using .env.example."
    }
}
# [1/4] check-input 校验原始 APK
# [2/4] native_runner/probe/build_probe.ps1 -NdkRoot $ndk   <- 用 NDK 编译 libcrprobe.so
# [3/4] apktool decode -> build_engine_cluster_apk.ps1 打补丁 -> 签名
# [4/4] verify 签名后 APK
~~~

FirstLight_CR/check_original_game.ps1（已落盘）：
- 要求 MuMu 实例 ro.build.version.release 匹配 ^12（Android 12），root ADB，再跑 native_runner/offline_install --check-original 校验 APK/资源。

FirstLight-Zero/README.md（已取到）：
- 「You need Python 3.12, a GPU for training, and **native battle engines for version 15.535.13**. This repository doesn't include the game client.」
- Quick start：pip install -r requirements.txt；python tests/test_consistency.py（注释 needs no engine）。
- 关于 native_runner：「The battle environment layer, **trimmed from FirstLight CR**, with the probe source in native_runner/probe/」→ **同样需要真引擎**（probe 注入 + 自建 engine 进程），只是砍掉了训练外围。

**结论**：
- 纯 Python、不需要 APK 的部分（按 README/脚本文档判断）：tests/test_consistency.py（明确「needs no engine」）、policy service HTTP 接口（docs/policy_service.md）、回放导出/校验工具（tools/）、checkpoint 加载推理。
- **但本机一份都没跑起来**：源码目录在残片里根本不存在（克隆失败），Zero 的 quick start 需要完整的 firstlight_zero/ 包与 tests/ 文件；没有任何可执行的 Python 入口被拿到。

### 2.3 阻塞点与解除条件

| 阻塞 | 解除 | 估计 |
|---|---|---|
| GitHub 克隆 TLS 失败（只得残片） | 网络恢复后 git clone --depth 1；Zero 源码约 16MB + checkpoints 49MB，CR 更大；亦可用代理 | 5~20 分钟 |
| 需要 Python 3.12 | 本机主仓库 3.13；需另装 3.12（uv/pyenv 或 WSL 内） | 10 分钟 |
| 构建 probe 需 Null's Royale APK | 用户自备 APK（版权与 ToS 风险高） | 不可自动化 |
| 需 MuMu Player Android 12 + root + ARM64 | 本机未装任何模拟器 | 30~60 分钟 + 合规风险 |
| JDK17 + Android SDK build-tools + NDK | 本机未装 Android SDK/NDK | 1~3GB 下载，30~60 分钟 |
| apktool 2.12.1 | 脚本自动下载（GitHub release，同样受网络影响） | 由网络决定 |

**总工作量：即使网络完全正常，构建出可用 FirstLight CR 引擎约需半天~1 天（且需用户提供 APK 并在 MuMu 上跑通）；Zero 在有引擎后 2~4 小时。**

### 2.4 对本项目分析的价值

- **零可复用代码**（本机未拿到源码）。价值在于**架构情报**：FirstLight = 「从 APK 中抽出游戏客户端，把 probe 打进 libgame，用 native engine 进程对战」，是离线保真度最高、但移植性与合规成本也最高的路线（绑定 APK 版本 15.535.13、MuMu Android 12）。
- checkpoint 规模可作参考：CR 系 V4 actor-critic（Everlight 16.8M 参数、5 个 checkpoint）、Zero 1.17M 自博弈模型（v50~v1500）——对「模型容量 vs 数据依赖」有参考意义。
- **不建议**作为团队复现基线：APK 注入 + 私有内存读取属于 ToS 高风险区，无法在 CI/服务器稳定复现。

---

## 3. 项目三：jason-xii/daybreak-cr

仓库：https://github.com/jason-xii/daybreak-cr （README：replays -> native engine -> imitation learning -> live play；tests 不依赖引擎/模拟器/GPU）

### 3.1 目标

克隆后跑 tests/，记录通过率；验证其数据契约/观测编码是否有参考价值。

### 3.2 实际执行与结果

**① 克隆成功**

~~~text
wsl git clone --depth 1 https://github.com/jason-xii/daybreak-cr.git   -> EXIT 0
D:\Projects\_repro\daybreak-cr （约 79MB，含 .venv）
~~~

**② Windows 侧 venv + 依赖（成功）**

~~~powershell
D:\dev\runtimes\python\python.exe -m venv D:\Projects\_repro\daybreak-cr\.venv
.venv\Scripts\python.exe -m pip install numpy pytest
.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
~~~

~~~text
Python 3.13.14 [MSC v.1944 64 bit (AMD64)]
numpy 2.5.5
torch 2.15.0+cpu
~~~

**③ 跑 tests：收集阶段即失败（POSIX-only 依赖）**

~~~powershell
cd D:\Projects\_repro\daybreak-cr
.venv\Scripts\python.exe -m pytest -q tests
~~~

~~~text
ERROR collecting tests/test_engine.py / test_engine_budget.py / test_ppo.py / test_actor_sockets.py
cr\engine.py:9: in <module>
    import resource
E   ModuleNotFoundError: No module named 'resource'

ERROR collecting tests/test_deck_curriculum.py
experiments\deck_curriculum.py:10: in <module>
    import fcntl
E   ModuleNotFoundError: No module named 'fcntl'

=========================== short test summary info ===========================
ERROR tests/test_actor_sockets.py
ERROR tests/test_deck_curriculum.py
ERROR tests/test_engine.py
ERROR tests/test_engine_budget.py
ERROR tests/test_ppo.py
!!!!!!!!!!!!!!!!!!! Interrupted: 5 errors during collection !!!!!!!!!!!!!!!!!!!!
5 errors in 2.56s
~~~

→ **Windows 上拿不到通过率**：resource / fcntl 都是 Unix-only 模块，这是平台硬阻塞，不是补装依赖能解决的。

**④ WSL/Linux 侧尝试**

- 建 /tmp venv + pip install numpy pytest torch(cpu)：WSL 内 pip 报连接重置（ConnectionResetError(10054)），未完成；
- 备用 apt 安装 python3-numpy python3-pytest：因 WSL apt 代理指向不存在的 127.0.0.1:7890 而失败（APT_DB=100，见 0.3）；
- 理论路径明确：Linux 下 tests「checks it all without an engine, emulator or GPU」，测试大量用 numpy/torch 合成数据（tests/synthetic.py），不导入 native 引擎。

### 3.3 阻塞点与解除条件

| 阻塞 | 解除 | 估计 |
|---|---|---|
| Windows 缺 POSIX 模块（resource / fcntl） | 必须在 Linux/WSL 跑 | 0（换环境） |
| WSL apt 代理失效 | 删除 /etc/apt/apt.conf.d/90clashproxy 或改为可用代理，再 apt-get update | 2~5 分钟 |
| WSL 内 PyPI 连接重置 | 重试 / 换镜像 / 复用 Windows 侧 wheel 缓存 | 10~20 分钟 |
| torch CPU（约 200MB） | Windows 已证可装；WSL 同理 | 5~15 分钟 |
| clapha-engine（convert.py/arena.py） | 仓库不含，需自建；tests 不需要 | — |
| 私有 memory reader（play.py） | 不在仓库，需自备 ~/cr-clients/<name> | 不可得 |

结论：**⚠️ 部分** —— 克隆、venv、numpy/torch 全成功；测试套件在 Windows 结构性不可运行，换 WSL/Linux 可解除（10~30 分钟），本轮因网络未拿到通过率。

### 3.4 数据契约 / 观测编码的参考价值（源码级核对）

- cr/observation.py：PlayerView（单决策观测）、合法放置、时钟与圣水时序、vocabulary；纯 NumPy、无引擎依赖 —— 数据契约可直接阅读复用。
- assets/：game-build 表（卡费/稀有度、effects、放置掩码、replay 卡名、vocabulary、hero ability 费用）+ card_stats.json（28 字段）—— 可直接作为「卡牌数值 + 观测编码」的数据源，无需引擎。
- cr/policy.py：网络结构、checkpoint 加载（plain dict：config/weights/vocab）、动作采样（mask/temperature）—— 清晰的参考实现。
- tests/：17 个测试文件覆盖 observation / vocab / policy / engine budget / PPO / loop，且设计上不依赖引擎 —— 可作「无引擎单测」模板。
- 局限：convert.py 需 clapha-engine 适配器（不在仓库）；play.py 需私有内存 reader（真机/模拟器路线），这两块不可复现。

---

## 4. 复现清单表

| 项目 | 状态 | 用时（本轮） | 依赖 | 备注 |
|---|---|---|---|---|
| itzik123/ClashRoyaleAi | ❌ 阻塞（依赖拉取） | ~25 分钟 | VS2022+SDK+CMake+Py3.11（Windows）或 WSL g++/cmake/pybind11+Catch2 | WSL 克隆成功（864 文件）；CMake 配置卡在 pybind11 FetchContent（GitHub 443 不通）；未编译、未跑 715 测试、未复现 10ms 与 6.9µs；bench 脚本已就位 |
| Jaasssoooonnnnn/FirstLight_CR | ❌ 阻塞 | ~20 分钟 | Null's Royale APK、MuMu Android12 root ARM64、JDK17、SDK build-tools、NDK、apktool | 仅拿到 README + checkpoints（171.7MB 全是 .pt）；源码目录缺失；构建脚本硬校验 5 项输入 |
| Jaasssoooonnnnn/FirstLight-Zero | ❌ 阻塞 | ~10 分钟 | 同上 + 完整克隆 | 仅 README + checkpoints（49.1MB）；test_consistency.py 自称无需引擎但文件没取到；native_runner 仍需真引擎 |
| jason-xii/daybreak-cr | ⚠️ 部分（Windows 不可跑，Linux 待验证） | ~20 分钟 | Linux/WSL + numpy/pytest/torch | 克隆成功；Windows venv 装好 numpy 2.5.5 + torch 2.15.0+cpu；pytest 因 resource/fcntl 在收集阶段失败；WSL 依赖安装受网络/代理阻塞 |

---

## 5. 后续可用性判定

### 5.1 可以直接用于后续分析的结果

1. **ClashRoyaleAi 的性能基准与方法论**：docs/RESEARCH.md Table 2.6（fast 4.85µs/tick、full 5.63µs/tick、snapshot 6.9µs、reset 83µs、obs→Python 75µs）+ tools/benchmark/bench_engine.py 的可执行协议。可直接作为「引擎 + 快照搜索」路线的成本模型（本机未跑，但数字来自项目自测，附测量条件）。
2. **ClashRoyaleAi 的引擎设计事实**：10 tick/s、13,977 维观测、132 卡/41 进化、header-only + pybind11、Catch2 715 用例；Windows 需 VS2022 + Python 3.11，Linux/macOS 可 pip install .
3. **FirstLight 的架构情报**：APK 注入 + probe + native engine 进程的完整链路、版本绑定（15.535.13）、MuMu Android 12 要求、模型规模（CR 系 16.8M / Zero 1.17M）。可用于「保真度 vs 合规/可移植性」章节，但**不应作为复现基线**。
4. **daybreak-cr 的数据契约**：cr/observation.py 的 PlayerView / vocab / 合法放置 / 时钟时序，assets/ 的卡片数值表，cr/policy.py 的模型接口与 plain-dict checkpoint 格式。可直接借鉴到本项目数据管线（无需引擎）。
5. **daybreak-cr 的测试设计**：17 个不依赖引擎的测试文件 + synthetic 数据，可作本项目「仿真无关单测」模板。

### 5.2 必须换环境才能得到的结果

| 结果 | 需要环境 |
|---|---|
| ClashRoyaleEnv 实际 µs/tick、ms/match、snapshot µs、715 测试通过率 | Linux（WSL 即可）且能访问 GitHub 拉 pybind11/Catch2；或 Windows + VS2022 + Python 3.11 |
| FirstLight 纯 Python 部分（test_consistency / policy service / replay 工具） | 完整仓库（首次克隆成功）+ Python 3.12；不需要 APK |
| FirstLight native engine / probe / 真机对战 | Null's Royale APK + MuMu Android12 root ARM64 + JDK17 + Android SDK/NDK（合规高风险，不建议） |
| daybreak-cr tests 通过率 | Linux/WSL + numpy/pytest/torch（10~30 分钟） |
| daybreak-cr convert/arena/play | clapha-engine（自建）+ 私有 memory reader + 模拟器（不可得） |

---

## 附：关键证据位置

- 克隆仓库：D:\Projects\_repro\ClashRoyaleAi、D:\Projects\_repro\daybreak-cr
- FirstLight 残片：D:\Projects\_repro\FirstLight_CR、D:\Projects\_repro\FirstLight-Zero
- daybreak Windows 测试日志：D:\Projects\_repro\daybreak_pytest.log（收集错误原文）
- 本机环境探测输出见 §0（命令与原文均已附）
