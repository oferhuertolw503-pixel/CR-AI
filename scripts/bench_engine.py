"""最小引擎基准：用 royalesim 跑一场空对局，测量 ticks/s。

用法：.venv\Scripts\python scripts\bench_engine.py [ticks]
"""
from __future__ import annotations

import json
import statistics
import sys
import time

import royalesim


DECK = ["Knight", "Archer", "Goblins", "Giant", "Musketeer", "Fireball", "Arrows", "Skeletons"]


def build(seed: int = 0) -> royalesim.Battle:
    b = royalesim.Battle(card_names=None, slot_of_k=[[0, 1, 2], [0, 1, 2]])
    ids = {row[0]: i for i, row in enumerate(json.loads(b.catalogue_json()))}
    deck = [ids[name] for name in DECK]
    b.reset(seed=seed, decks=[deck, deck], shuffle=1, start_tick=0,
            elixir_milli=[5000, 5000], tower_hp=None, spawns=[])
    return b


def run(ticks: int = 18_000, steps: int = 900) -> dict:
    b = build()
    per = ticks // steps
    t0 = time.perf_counter()
    for _ in range(steps):
        b.step([], per)
    dt = time.perf_counter() - t0
    return {"ticks": steps * per, "seconds": round(dt, 4), "ticks_per_s": round(steps * per / dt),
            "us_per_tick": round(dt / (steps * per) * 1e6, 2)}


if __name__ == "__main__":
    ticks = int(sys.argv[1]) if len(sys.argv) > 1 else 18_000
    runs = [run(ticks) for _ in range(3)]
    for r in runs:
        print(r)
    print("median ticks/s:", statistics.median(r["ticks_per_s"] for r in runs))
    print("royalesim", getattr(royalesim, "__version__", "?"))
