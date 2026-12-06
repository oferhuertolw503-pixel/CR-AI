#!/usr/bin/env bash
# Mac（Apple Silicon）一键搭建与冒烟测试。
# 用法：bash scripts/mac_bootstrap.sh [--train]
# 说明：只装依赖 + 跑基准；--train 会额外生成 configs/mac.json 并跑 1 个迭代。
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

echo "== 1/5 检查环境 =="
uname -m
if ! command -v python3.12 >/dev/null 2>&1; then
  echo "缺少 python3.12：brew install python@3.12  或  curl -LsSf https://astral.sh/uv/install.sh | sh 后 uv python install 3.12"
  exit 1
fi
python3.12 --version

echo "== 2/5 创建虚拟环境 =="
if [ ! -d .venv ]; then python3.12 -m venv .venv; fi
source .venv/bin/activate
python -m pip install -U pip >/dev/null

echo "== 3/5 安装 RoyaleGym 全家桶（含 torch arm64） =="
pip install "royalegym[all]"

echo "== 4/5 校验 =="
python - <<'PY'
import platform, torch, royalesim
print("machine:", platform.machine())
print("torch:", torch.__version__, "| mps:", torch.backends.mps.is_available())
print("royalesim:", getattr(royalesim, "__version__", "?"))
PY

echo "== 5/5 基准 =="
python scripts/bench_engine.py 18000
python scripts/smoke_env.py 3

if [ "$#" -ge 1 ] && [ "$1" = "--train" ]; then
  echo "== 额外：生成 Mac 训练配置并跑 1 个迭代 =="
  python -m royalelearn config --profile laptop -o configs/mac.json
  python - <<'PY'
import json, pathlib
p = pathlib.Path("configs/mac.json")
c = json.loads(p.read_text())
c["run_name"] = "mac-smoke"
c["timestep_limit"] = 2048
c["net"].update({"channels": 32, "blocks": 2, "card_embed": 32,
                 "device": "mps", "autocast_dtype": "float32"})
c["ppo"].update({"timesteps_per_iteration": 2048, "batch_size": 1024,
                 "minibatch_size": 256, "n_epochs": 1})
c["rollout"].update({"workers": 2, "games_per_worker": 8})
p.write_text(json.dumps(c, indent=2))
print("wrote configs/mac.json")
PY
  git add configs/mac.json
  git commit -q -m "chore: Mac 训练配置（冒烟）" || true
  python -m royalelearn train --config configs/mac.json
fi

echo "== 完成 =="