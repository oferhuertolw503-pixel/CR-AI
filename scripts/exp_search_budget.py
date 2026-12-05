"""实验：决策时刻的搜索预算（快照/回滚 + 前向模拟）。

回答一个工程问题：在 0.5 s 的真实决策预算内，能跑多少次「快照-模拟-回滚」。
这是判断 MCTS / 规划类方法在 CR 上是否可行的关键数字。

用法：.venv\\Scripts\\python.exe scripts\\exp_search_budget.py
"""
from __future__ import annotations

import json
import statistics as st
import time

import royalesim

DECK = ["Knight", "Archer", "Goblins", "Giant", "Musketeer", "Fireball", "Arrows", "Skeletons"]
TICKS_PER_S = 20


def new_battle(seed: int = 0) -> royalesim.Battle:
    b = royalesim.Battle(card_names=None, slot_of_k=[[0, 1, 2], [0, 1, 2]])
    ids = {row[0]: i for i, row in enumerate(json.loads(b.catalogue_json()))}
    deck = [ids[n] for n in DECK]
    b.reset(seed=seed, decks=[deck, deck], shuffle=1, start_tick=0,
            elixir_milli=[5000, 5000], tower_hp=None, spawns=[])
    return b


def timed(fn, n: int = 200) -> dict:
    xs = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        xs.append(time.perf_counter() - t)
    return {"mean_us": round(st.mean(xs) * 1e6, 1), "p50_us": round(st.median(xs) * 1e6, 1),
            "p95_us": round(sorted(xs)[int(0.95 * len(xs))] * 1e6, 1)}


def main() -> None:
    b = new_battle()
    # 先推进到中局（双方各放一个单位）
    b.step([(0, 0, 9000 * 18, 10000 * 18), (1, 0, 9000 * 18, 46000 * 18)], 400)

    raw = b.save()
    print(f"snapshot size: {len(raw)} bytes")

    snap = b.save()
    print("save:", timed(lambda: b.save(), 300))
    print("load:", timed(lambda: b.load(snap), 300))

    # 纯前向模拟：从当前局面推进 200 tick（10 s 游戏时间）
    def rollout_200() -> None:
        b.load(snap)
        b.step([], 200)

    print("rollout 200 tick (含 load):", timed(rollout_200, 100))

    # 不同前瞻长度的模拟成本
    for horizon in (20, 100, 200, 500):
        def run(h=horizon) -> None:
            b.load(snap)
            b.step([], h)
        r = timed(run, 100)
        print(f"horizon={horizon:4d} tick ({horizon / TICKS_PER_S:5.1f}s game): "
              f"mean {r['mean_us']:8.1f} us  p95 {r['p95_us']:8.1f} us")

    # 决策预算换算
    print("\n每个 0.5 s 决策预算内可完成的模拟次数（保守用 p95）:")
    for horizon in (20, 100, 200, 500):
        def run(h=horizon) -> None:
            b.load(snap)
            b.step([], h)
        r = timed(run, 100)
        budget = 0.5 * 1e6
        print(f"  horizon {horizon:4d} tick: {int(budget / r['p95_us']):5d} 次")

    # 单进程批量对局吞吐（用于估训练数据生产）
    t0 = time.perf_counter()
    games = 20
    for seed in range(games):
        bb = new_battle(seed)
        tick = 0
        while True:
            st_ = json.loads(bb.state_json())
            if st_["game_over"]:
                break
            bb.step([], 200)      # 盲推：双方不出牌
            tick += 200
    dt = time.perf_counter() - t0
    print(f"\n空对局生产: {games} 局 / {dt:.2f}s = {games / dt:.1f} 局/s（单进程，双方不出牌）")


if __name__ == "__main__":
    main()
