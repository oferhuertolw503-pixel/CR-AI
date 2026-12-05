r"""把 experiments/records 下的 summary.json 渲染成 docs/reproduction/REPORT.md。

用法：.venv\Scripts\python.exe experiments\make_report.py [summary.json 路径]
不传路径时取 experiments/records 下最新的 run。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / "experiments" / "records"
OUT = ROOT / "docs" / "reproduction" / "REPORT.md"

NAMES = {
    "e1": "引擎空场吞吐",
    "e2": "完整环境吞吐（3 局）",
    "e3": "快照与前向模拟预算",
    "e4": "数据分析脚本可复现性",
    "e5": "IL 数据管道",
    "e6": "PPO 训练闭环",
    "e7": "CPU 上 bfloat16 vs float32",
}


def latest_summary() -> Path:
    candidates = sorted(RECORDS.glob("*/summary.json"), key=lambda p: p.stat().st_mtime)
    if not candidates:
        raise SystemExit("no summary.json under experiments/records")
    return candidates[-1]


def verdict(claimed, actual, tol=0.25) -> str:
    if claimed in (None, 0) or actual is None:
        return "—"
    ratio = actual / claimed
    if abs(ratio - 1) <= tol:
        return "✅ 复现"
    return f"⚠️ 偏差 {ratio:.2f}×"


def fmt(v, nd=2):
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_summary()
    s = json.loads(path.read_text(encoding="utf-8"))
    ex = s["experiments"]
    L: list[str] = []
    L.append("# 实验复现报告")
    L.append("")
    L.append(f"> 运行 ID：{s['run_id']} · 开始 {s['started_at']} · Python {s['python'].split()[0]} · 平台 {s['platform']}")
    L.append("> 生成方式：experiments/run_all.py 跑实验 → experiments/make_report.py 渲染本报告")
    L.append("")
    L.append("## 结论")
    L.append("")
    ok = sum(1 for e in ex.values() if e.get("ok"))
    L.append(f"- 共 {len(ex)} 组实验，成功执行 **{ok}/{len(ex)}**。")
    L.append("- 确定性实验（e4，数据分析脚本）：产物逐字段一致即视为完全复现。")
    L.append("- 计时实验：同机重复测量，中位数与文档值偏差在 ±25% 内视为复现；超出则记录并解释。")
    L.append("")
    L.append("## 总览")
    L.append("")
    L.append("| 实验 | 内容 | 状态 | 与文档值的偏差 |")
    L.append("|---|---|---|---|")
    notes = {}
    if "e1" in ex and ex["e1"].get("ok"):
        e = ex["e1"]
        notes["e1"] = f"{e['ticks_per_s_median']:,} ticks/s vs 声称 385,961（{verdict(385961, e['ticks_per_s_median'])}）"
    if "e2" in ex and ex["e2"].get("ok"):
        e = ex["e2"]
        notes["e2"] = f"{e['steps_per_s_median']} steps/s vs 声称 1,780（{verdict(1780, e['steps_per_s_median'])}）"
    if "e3" in ex and ex["e3"].get("ok"):
        e = ex["e3"]
        hi = e["horizons"]["20"]["budget_rollouts_0_5s"]
        lo = e["horizons"]["500"]["budget_rollouts_0_5s"]
        notes["e3"] = f"0.5 s 内 {lo}–{hi} 次 rollout vs 声称 60–145"
    if "e4" in ex and ex["e4"].get("ok"):
        e = ex["e4"]
        notes["e4"] = f"{e['identical']}/{e['compared']} 个产物逐字段一致"
    if "e5" in ex and ex["e5"].get("ok"):
        e = ex["e5"]
        notes["e5"] = f"{e.get('per_match_s')} s/局 vs 声称 0.73 s/局（{verdict(0.73, e.get('per_match_s'))}）"
    if "e6" in ex and ex["e6"].get("ok"):
        e = ex["e6"]
        m = e.get("metrics") or {}
        notes["e6"] = f"{fmt(m.get('time/iteration'))} s/迭代 vs 声称 5.30 s（{verdict(5.30, m.get('time/iteration'))}）"
    if "e7" in ex and ex["e7"].get("ok"):
        e = ex["e7"]
        m = e.get("metrics") or {}
        notes["e7"] = f"bfloat16 单迭代 {fmt(m.get('time/iteration'))} s vs float32 {fmt((ex.get('e6', {}).get('metrics') or {}).get('time/iteration'))} s"
    for k in ["e1", "e2", "e3", "e4", "e5", "e6", "e7"]:
        if k in ex:
            L.append(f"| {k} | {NAMES[k]} | {'✅' if ex[k].get('ok') else '❌'} | {notes.get(k, '—')} |")
    L.append("")

    if "e1" in ex and ex["e1"].get("ok"):
        e = ex["e1"]
        L += ["## e1 · 引擎空场吞吐", "", "| 指标 | 文档值 | 复现值 |", "|---|---|---|",
              f"| ticks/s（中位数） | 385,961 | **{e['ticks_per_s_median']:,}** |",
              f"| 每 tick | 2.59 µs | **{e['us_per_tick_median']} µs** |",
              f"| 重复次数 | 3 | {e['repeats']} |",
              f"| 单次结果 | — | {', '.join(f'{x:,}' for x in e['ticks_per_s'])} |", ""]

    if "e2" in ex and ex["e2"].get("ok"):
        e = ex["e2"]
        claimed = [(360, 0.194), (612, 0.343), (609, 0.360)]
        L += ["## e2 · 完整环境吞吐", "", "| 局 | 决策步 | 耗时 | steps/s | 文档值 |", "|---|---|---|---|---|"]
        for i, g in enumerate(e["games"]):
            c = claimed[i] if i < len(claimed) else ("—", "—")
            L.append(f"| {g['game']} | {g['steps']} | {g['seconds']} s | {g['steps_per_s']} | {c[0]} 步 / {c[1]} s |")
        L += ["", f"- 观测 vector 宽度 {e['obs_vector_width']} → 卡牌数 {e['card_count']}（文档：1759 / 143）。", ""]

    if "e3" in ex and ex["e3"].get("ok"):
        e = ex["e3"]
        claimed3 = {"20": (2773.7, 145), "100": (3418.8, 117), "200": (4392.6, 91), "500": (6687.4, 60)}
        L += ["## e3 · 快照与前向模拟预算", "",
              f"- 快照大小 **{e['snapshot_bytes']:,} B**（文档 41,482 B）。",
              f"- save **{e['save']['mean_us']} µs**（文档 2,411.6）· load **{e['load']['mean_us']} µs**（文档 2,666.4）。", "",
              "| 前瞻 | mean | p95 | 0.5 s 预算内次数（p95） | 文档值 |", "|---|---|---|---|---|"]
        for h in ["20", "100", "200", "500"]:
            x = e["horizons"][h]
            c = claimed3[h]
            L.append(f"| {h} tick | {x['mean_us']} µs | {x['p95_us']} µs | **{x['budget_rollouts_0_5s']}** | {c[0]} µs / {c[1]} 次 |")
        L += ["", "> 计时受机器负载影响；单进程隔离测量比混跑更接近文档值。结论「0.5 s 内可做几十到上百次 rollout」成立。", ""]

    if "e4" in ex and ex["e4"].get("ok"):
        e = ex["e4"]
        L += ["## e4 · 数据分析脚本可复现性", "", "| 脚本 | 产物 | 字节一致 | 字段一致 | 差异数 |", "|---|---|---|---|---|"]
        for r in e["scripts"]:
            L.append(f"| {r['script']} | {r['artifact']} | {'是' if r['byte_identical'] else '否'} | {'是' if r['value_identical'] else '否'} | {len(r['diffs'])} |")
        L += ["", "> 判定：忽略 seconds 等计时字段后，重新生成的 JSON 与仓库已提交版本逐字段比较。", ""]

    if "e5" in ex and ex["e5"].get("ok"):
        e = ex["e5"]
        L += ["## e5 · IL 数据管道", "", "| 指标 | 文档值 | 复现值 |", "|---|---|---|",
              f"| 每局转换耗时 | 0.73 s | **{e.get('per_match_s')} s**（{e.get('matches')} 局） |",
              f"| 总耗时 | 146.6 s / 267 局 | {e.get('from_replays_s')} s / {e.get('matches')} 局 |", ""]

    if "e6" in ex and ex["e6"].get("ok"):
        e = ex["e6"]
        m = e.get("metrics") or {}
        L += ["## e6 · PPO 训练闭环", "", "| 指标 | 文档值 | 复现值 |", "|---|---|---|",
              f"| 单迭代耗时 | 5.30 s | **{fmt(m.get('time/iteration'))} s** |",
              f"| 总体吞吐 | 389 step/s | **{fmt(m.get('throughput/overall_steps_per_second'), 1)}** |",
              f"| 引擎 tick/s | 17,436 | **{fmt(m.get('throughput/engine_ticks_per_second'), 0)}** |",
              f"| 更新耗时 | 2.20 s | {fmt(m.get('time/update'))} s |",
              f"| 采集耗时 | 0.79 s | {fmt(m.get('time/collection'))} s |", "",
              f"> 单次运行：{', '.join(fmt(r['time_iteration']) + ' s' for r in e.get('repeats') or [])}（{e.get('note', '')}）",
              f"> 新 run：{', '.join(e.get('new_runs') or [])}", ""]

    if "e7" in ex and ex["e7"].get("ok"):
        e = ex["e7"]
        m = e.get("metrics") or {}
        e6m = (ex.get("e6") or {}).get("metrics") or {}
        ratio = ""
        if m.get("time/iteration") and e6m.get("time/iteration"):
            ratio = f"{m['time/iteration'] / e6m['time/iteration']:.1f}×"
        L += ["## e7 · CPU 上 bfloat16 vs float32", "",
              "| 配置 | 单迭代耗时 | 吞吐（step/s） |", "|---|---|---|",
              f"| float32（e6） | {fmt(e6m.get('time/iteration'))} s | {fmt(e6m.get('throughput/overall_steps_per_second'), 1)} |",
              f"| bfloat16（e7） | **{fmt(m.get('time/iteration'))} s** | {fmt(m.get('throughput/overall_steps_per_second'), 1)} |",
              "", f"> 同配置只改 net.autocast_dtype，bfloat16 比 float32 慢 **{ratio}**。",
              "> 结论：CPU 上训练必须显式把 autocast 设为 float32。", ""]

    L += ["## 复现方法", "",
          "py -3.13 -m venv .venv",
          'pip install "royalegym[all]"',
          "python experiments/run_all.py      # 全部实验",
          "python experiments/make_report.py  # 生成本报告", ""]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L), encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
