"""环境冒烟测试：用 RoyaleGym + RoyaleSim 跑完整对局，测吞吐。

用法：.venv\\Scripts\\python.exe scripts\\smoke_env.py [games]
"""
from __future__ import annotations

import time

import numpy as np
from royalegym import (
    ClashParallelEnv, CombinedReward, CrownReward, DefaultStateMutator, GameOverCondition,
    RustEngine, SpatialObsBuilder, TileActionParser, TowerHPReward, WinLossReward,
)

DECK = ["Knight", "Archer", "Giant", "Minions", "Fireball", "Zap", "Cannon", "Musketeer"]
DECISION_MS = 500  # 每 0.5 s 游戏时间做一次决策


def build_env() -> ClashParallelEnv:
    return ClashParallelEnv(
        RustEngine(),
        state_mutator=DefaultStateMutator(decks=[DECK, DECK]),
        obs_builder=SpatialObsBuilder(),
        action_parser=TileActionParser(),
        reward_fn=CombinedReward([(WinLossReward(), 1.0), (CrownReward(), 0.2), (TowerHPReward(), 0.1)]),
        termination_cond=GameOverCondition(),
        truncation_cond=None,
        decision_ms=DECISION_MS,
    )


def legal(mask: np.ndarray, rng: np.random.Generator) -> int:
    idx = np.flatnonzero(mask)
    return int(idx[rng.integers(len(idx))])


def play_one(env: ClashParallelEnv, seed: int, rng: np.random.Generator) -> dict:
    obs, _ = env.reset(seed=seed)
    steps = 0
    t0 = time.perf_counter()
    done = False
    while not done:
        actions = {a: legal(obs[a]["action_mask"], rng) for a in env.agents}
        obs, rewards, term, trunc, info = env.step(actions)
        steps += 1
        done = all(term.values())
    dt = time.perf_counter() - t0
    return {"steps": steps, "seconds": round(dt, 3), "steps_per_s": round(steps / dt), "rewards": rewards,
            "ticks": steps * (DECISION_MS // 50)}


if __name__ == "__main__":
    import sys

    games = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    rng = np.random.default_rng(0)
    env = build_env()
    for g in range(games):
        r = play_one(env, seed=g, rng=rng)
        print(f"game {g}: {r}")
    vec = env.observation_space("blue")["vector"].shape[0]
    print(f"vector_width={vec} card_count={(vec - 43) // 12}")
