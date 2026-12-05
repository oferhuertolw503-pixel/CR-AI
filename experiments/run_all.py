r"""复现 docs/research/05、08、12 中报告的全部实验。

用法（在仓库根目录）::

    .venv\Scripts\python.exe experiments\run_all.py             # 全部
    .venv\Scripts\python.exe experiments\run_all.py --only e1,e2  # 指定实验

每个实验都在独立子进程里执行（--single 模式），避免上一个实验的线程/内存状态污染计时。

产物写入 experiments/records/<run_id>/：每个实验一个 JSON + 汇总 REPORT.md。
设计原则：
1. 每个实验都从零启动，不依赖上一次进程的状态；
2. 确定性实验与仓库里已提交的结果逐字节/逐字段比较（e4）；
3. 时间类实验重复多次，报告区间而不是单次值。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
RECORDS = ROOT / "experiments" / "records"

VOLATILE_KEYS = {"seconds", "elapsed", "runtime", "took", "wall_seconds", "duration_s"}


def log(*args) -> None:
    print(*args, flush=True)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip_volatile(obj):
    if isinstance(obj, dict):
        return {k: strip_volatile(v) for k, v in obj.items() if k not in VOLATILE_KEYS}
    if isinstance(obj, list):
        return [strip_volatile(v) for v in obj]
    return obj


def diff_paths(a, b, path: str = "", out: list | None = None) -> list:
    if out is None:
        out = []
    if type(a) is not type(b):
        out.append(f"{path}: type {type(a).__name__} != {type(b).__name__}")
        return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{path}/{k}: missing in new")
            elif k not in b:
                out.append(f"{path}/{k}: missing in old")
            else:
                diff_paths(a[k], b[k], f"{path}/{k}", out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"{path}: len {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diff_paths(x, y, f"{path}[{i}]", out)
    elif a != b:
        out.append(f"{path}: {a!r} != {b!r}")
    return out


def run_py(args, timeout: int = 3600) -> dict:
    t0 = time.perf_counter()
    cp = subprocess.run([str(PY), *map(str, args)], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return {
        "cmd": " ".join(map(str, args)),
        "rc": cp.returncode,
        "wall_seconds": round(time.perf_counter() - t0, 2),
        "stdout": cp.stdout[-12000:],
        "stderr": cp.stderr[-6000:],
    }


# ---------------------------------------------------------------- e1 引擎吞吐
def e1_engine(repeats: int = 5) -> dict:
    import royalesim

    def build():
        b = royalesim.Battle(card_names=None, slot_of_k=[[0, 1, 2], [0, 1, 2]])
        ids = {row[0]: i for i, row in enumerate(json.loads(b.catalogue_json()))}
        deck = [ids[n] for n in ["Knight", "Archer", "Goblins", "Giant", "Musketeer", "Fireball", "Arrows", "Skeletons"]]
        b.reset(seed=0, decks=[deck, deck], shuffle=1, start_tick=0, elixir_milli=[5000, 5000], tower_hp=None, spawns=[])
        return b

    rates, per_tick = [], []
    for _ in range(repeats):
        b = build()
        t0 = time.perf_counter()
        for _ in range(900):
            b.step([], 20)
        dt = time.perf_counter() - t0
        rates.append(round(900 * 20 / dt))
        per_tick.append(round(dt / (900 * 20) * 1e6, 3))
    return {
        "repeats": repeats,
        "ticks_per_s": rates,
        "ticks_per_s_median": int(statistics.median(rates)),
        "us_per_tick_median": round(statistics.median(per_tick), 3),
        "royalesim_version": getattr(royalesim, "__version__", "unknown"),
        "claimed": {"ticks_per_s_median": 385961, "us_per_tick": 2.59},
    }


# ------------------------------------------------------------ e2 完整环境吞吐
def e2_env(games: int = 3) -> dict:
    import numpy as np
    from royalegym import (ClashParallelEnv, CombinedReward, CrownReward, DefaultStateMutator,
                           GameOverCondition, RustEngine, SpatialObsBuilder, TileActionParser,
                           TowerHPReward, WinLossReward)

    deck = ["Knight", "Archer", "Giant", "Minions", "Fireball", "Zap", "Cannon", "Musketeer"]
    env = ClashParallelEnv(
        RustEngine(),
        state_mutator=DefaultStateMutator(decks=[deck, deck]),
        obs_builder=SpatialObsBuilder(),
        action_parser=TileActionParser(),
        reward_fn=CombinedReward([(WinLossReward(), 1.0), (CrownReward(), 0.2), (TowerHPReward(), 0.1)]),
        termination_cond=GameOverCondition(),
        truncation_cond=None,
        decision_ms=500,
    )
    rng = np.random.default_rng(0)
    rows = []
    for g in range(games):
        obs, _ = env.reset(seed=g)
        steps = 0
        t0 = time.perf_counter()
        done = False
        while not done:
            actions = {a: int(rng.choice(np.flatnonzero(obs[a]["action_mask"]))) for a in env.agents}
            obs, _, term, _, _ = env.step(actions)
            steps += 1
            done = all(term.values())
        dt = time.perf_counter() - t0
        rows.append({"game": g, "steps": steps, "seconds": round(dt, 3), "steps_per_s": round(steps / dt)})
    vec = env.observation_space("blue")["vector"].shape[0]
    return {
        "games": rows,
        "steps_per_s_median": int(statistics.median(r["steps_per_s"] for r in rows)),
        "obs_vector_width": vec,
        "card_count": (vec - 43) // 12,
        "claimed": {"steps_per_s": 1780, "game_seconds": [0.194, 0.343, 0.360], "games_steps": [360, 612, 609]},
    }


# ------------------------------------------------------------ e3 搜索预算
def e3_search(rounds: int = 150) -> dict:
    import royalesim

    b = royalesim.Battle(card_names=None, slot_of_k=[[0, 1, 2], [0, 1, 2]])
    ids = {row[0]: i for i, row in enumerate(json.loads(b.catalogue_json()))}
    deck = [ids[n] for n in ["Knight", "Archer", "Goblins", "Giant", "Musketeer", "Fireball", "Arrows", "Skeletons"]]
    b.reset(seed=0, decks=[deck, deck], shuffle=1, start_tick=0, elixir_milli=[5000, 5000], tower_hp=None, spawns=[])
    b.step([(0, 0, 9000 * 18, 10000 * 18), (1, 0, 9000 * 18, 46000 * 18)], 400)
    snap = b.save()

    def timed(fn, n=rounds):
        xs = []
        for _ in range(n):
            t = time.perf_counter()
            fn()
            xs.append(time.perf_counter() - t)
        xs.sort()
        return {"mean_us": round(statistics.mean(xs) * 1e6, 1),
                "p50_us": round(xs[len(xs) // 2] * 1e6, 1),
                "p95_us": round(xs[int(0.95 * len(xs))] * 1e6, 1)}

    save = timed(lambda: b.save(), 300)
    load = timed(lambda: b.load(snap), 300)
    horizons = {}
    for h in (20, 100, 200, 500):
        def run(h=h):
            b.load(snap)
            b.step([], h)
        r = timed(run, 100)
        r["budget_rollouts_0_5s"] = int(0.5e6 / r["p95_us"])
        horizons[str(h)] = r
    return {
        "snapshot_bytes": len(snap),
        "save": save,
        "load": load,
        "horizons": horizons,
        "claimed": {"snapshot_bytes": 41482, "save_mean_us": 2411.6, "load_mean_us": 2666.4,
                    "rollouts_0_5s": {"20": 145, "100": 117, "200": 91, "500": 60}},
    }


# ------------------------------------------------- e4 数据分析脚本的可复现性
DATA_SCRIPTS = [
    ("analyze_replays.py", "data/analysis_replays.json"),
    ("analyze2.py", "data/analysis_replays2.json"),
    ("analyze3.py", "data/analysis_replays3.json"),
    ("analyze4.py", "data/analysis_replays4.json"),
    ("imbalance.py", "data/action_imbalance.json"),
    ("sim2real2.py", "data/sim2real_replay_validation.json"),
]


def e4_dataset() -> dict:
    out = {"scripts": [], "identical": 0, "compared": 0}
    for script, artifact in DATA_SCRIPTS:
        path = ROOT / artifact
        before = sha256(path) if path.exists() else None
        before_obj = strip_volatile(json.loads(path.read_text())) if path.exists() else None
        res = run_py([ROOT / "data" / "repro" / script], timeout=7200)
        after = sha256(path) if path.exists() else None
        after_obj = strip_volatile(json.loads(path.read_text())) if path.exists() else None
        diffs = diff_paths(before_obj, after_obj) if before_obj is not None and after_obj is not None else ["(missing artifact)"]
        row = {
            "script": script, "artifact": artifact, "rc": res["rc"], "wall_seconds": res["wall_seconds"],
            "sha256_before": before, "sha256_after": after,
            "byte_identical": before == after,
            "value_identical": not diffs,
            "diffs": diffs[:20],
            "stderr_tail": res["stderr"][-800:],
        }
        out["compared"] += 1
        out["identical"] += int(row["value_identical"])
        out["scripts"].append(row)
        log(f"  e4 {script}: rc={row['rc']} byte_id={row['byte_identical']} value_id={row['value_identical']} diffs={len(diffs)}")
    return out


# ---------------------------------------------------------------- e5 IL 管道
def e5_il(matches: int = 100) -> dict:
    script = RECORDS / "_e5_il_inline.py"
    script.write_text(
        "import sys, time, json\n"
        "from royalegym import make_env\n"
        "from royaleimitate import from_replays\n"
        "from royalelearn import Learner\n"
        f"matches = {matches}\n"
        "t0 = time.perf_counter()\n"
        "learner = Learner(make_env, save_dir='runs/repro-il')\n"
        "t1 = time.perf_counter()\n"
        "demos = from_replays(learner, 'runs/repro-human-demos', matches=matches)\n"
        "t2 = time.perf_counter()\n"
        "print(json.dumps({'learner_init_s': round(t1-t0,2), 'from_replays_s': round(t2-t1,2), "
        "'per_match_s': round((t2-t1)/matches,3), 'matches': matches}))\n",
        encoding="utf-8")
    res = run_py([script], timeout=3600)
    row = {"rc": res["rc"], "wall_seconds": res["wall_seconds"], "stdout_tail": res["stdout"][-3000:],
           "stderr_tail": res["stderr"][-2000:], "claimed": {"per_match_s": 0.73, "matches": 267}}
    for line in res["stdout"].strip().splitlines()[::-1]:
        if line.startswith("{"):
            try:
                row.update(json.loads(line))
                break
            except Exception:
                continue
    return row


# ---------------------------------------------------------------- e6 PPO 闭环
def e6_ppo(config: str = "configs/smoke-tiny.json") -> dict:
    runs_dir = ROOT / "runs"
    before = {p.name for p in runs_dir.iterdir() if p.is_dir()} if runs_dir.exists() else set()
    res = run_py(["-m", "royalelearn", "train", "--config", config], timeout=3600)
    after = {p.name for p in runs_dir.iterdir() if p.is_dir()} if runs_dir.exists() else set()
    new = sorted(after - before)
    out = {"rc": res["rc"], "wall_seconds": res["wall_seconds"], "new_runs": new,
           "stderr_tail": res["stderr"][-1500:], "claimed": {"iteration_seconds": 5.30, "overall_steps_per_s": 389.1,
                                                             "engine_ticks_per_s": 17436}}
    if new:
        metrics = runs_dir / new[0] / "metrics.jsonl"
        if metrics.exists():
            first = json.loads(metrics.read_text().splitlines()[0])
            out["metrics"] = {
                "time/iteration": first.get("time/iteration"),
                "throughput/overall_steps_per_second": first.get("throughput/overall_steps_per_second"),
                "throughput/engine_ticks_per_second": first.get("throughput/engine_ticks_per_second"),
                "time/update": first.get("time/update"),
                "time/collection": first.get("time/collection"),
                "rss_peak_mb": first.get("health/rss_peak_mb") or first.get("rss_peak_mb"),
            }
    return out


# ------------------------------------------------- e7 CPU 上 bfloat16 vs float32
def e7_bf16(timeout_s: int = 600) -> dict:
    """复现「CPU 上 bfloat16 autocast 极慢」：同一份 smoke 配置只改 dtype。"""
    runs_dir = ROOT / "runs"
    before = {p.name for p in runs_dir.iterdir() if p.is_dir()} if runs_dir.exists() else set()
    t0 = time.perf_counter()
    timed_out = False
    try:
        cp = subprocess.run([str(PY), "-m", "royalelearn", "train", "--config", "configs/smoke-bf16.json"],
                            cwd=ROOT, capture_output=True, text=True, timeout=timeout_s)
        rc, stdout, stderr = cp.returncode, cp.stdout, cp.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc, stdout, stderr = -9, (exc.stdout or b"").decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or ""), "timeout"
    wall = round(time.perf_counter() - t0, 1)
    after = {p.name for p in runs_dir.iterdir() if p.is_dir()} if runs_dir.exists() else set()
    out = {"rc": rc, "timed_out": timed_out, "wall_seconds": wall, "timeout_s": timeout_s,
           "stdout_tail": (stdout or "")[-1500:], "stderr_tail": (stderr or "")[-800:],
           "new_runs": sorted(after - before),
           "claimed": {"observation": "CPU 上 bfloat16 autocast 让 8,208 样本的 update 卡住 15 分钟以上；改 float32 后 5.3 s/迭代"}}
    if out["new_runs"]:
        metrics = runs_dir / out["new_runs"][0] / "metrics.jsonl"
        if metrics.exists():
            first = json.loads(metrics.read_text().splitlines()[0])
            out["metrics"] = {"time/iteration": first.get("time/iteration"),
                              "throughput/overall_steps_per_second": first.get("throughput/overall_steps_per_second")}
    return out


EXPERIMENTS = {"e1": e1_engine, "e2": e2_env, "e3": e3_search, "e4": e4_dataset, "e5": e5_il, "e6": e6_ppo,
               "e7": e7_bf16}


def run_single(key: str, out_file: Path) -> int:
    """在独立进程里跑一个实验并把结果写到 out_file。"""
    t0 = time.perf_counter()
    try:
        result = EXPERIMENTS[key]()
        result["ok"] = True
    except Exception as exc:  # noqa: BLE001
        result = {"ok": False, "error": repr(exc), "traceback": traceback.format_exc()[-3000:]}
        log("FAILED:", exc)
    result["wall_seconds"] = round(time.perf_counter() - t0, 1)
    out_file.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"  {key}: ok={result['ok']} wall={result['wall_seconds']}s")
    return 0 if result["ok"] else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="逗号分隔：e1,e2,...")
    ap.add_argument("--out", default=None)
    ap.add_argument("--single", default=None, help="内部使用：只跑一个实验")
    args = ap.parse_args()
    if args.single:
        out = Path(args.out) if args.out else RECORDS / f"single-{args.single}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        return run_single(args.single, out)

    only = [s.strip() for s in args.only.split(",")] if args.only else list(EXPERIMENTS)
    run_id = time.strftime("%Y%m%d-%H%M%S")
    outdir = Path(args.out) if args.out else RECORDS / run_id
    outdir.mkdir(parents=True, exist_ok=True)
    log(f"run_id={run_id} out={outdir}")

    summary = {"run_id": run_id, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "python": sys.version,
               "platform": sys.platform, "experiments": {}}
    for key in only:
        log(f"\n=== {key} ===")
        t0 = time.perf_counter()
        out_file = outdir / f"{key}.json"
        cp = subprocess.run([str(PY), str(Path(__file__)), "--single", key, "--out", str(out_file)],
                            cwd=ROOT, capture_output=True, text=True)
        if cp.stdout.strip():
            log(cp.stdout.rstrip())
        if cp.stderr.strip():
            log(cp.stderr[-1500:])
        if out_file.exists():
            summary["experiments"][key] = json.loads(out_file.read_text(encoding="utf-8"))
        else:
            summary["experiments"][key] = {"ok": False, "error": "no output file", "rc": cp.returncode}
        log(f"  done in {round(time.perf_counter() - t0, 1)}s")
    summary["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    (outdir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"\nsummary -> {outdir / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
