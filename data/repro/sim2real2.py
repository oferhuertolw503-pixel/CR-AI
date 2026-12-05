
import json, collections, time
import pyarrow.parquet as pq
from royalegym import make_env
from royaleimitate.replays import _battle_env, match_plan, _replay

t0 = time.time()
env = make_env()
battle = _battle_env(env)
catalogue = frozenset(card.name for card in battle.engine.cards())
rows = []
with pq.ParquetFile('data/raw/replays_part-000000.parquet') as f:
    for b in f.iter_batches(batch_size=64, columns=['payload_json']):
        rows.extend(b.to_pylist())
        if len(rows) >= 500: break
reasons = collections.Counter(); attempted = 0
crown_match = 0; winner_match = 0; n = 0
dur_err = []; hp_err = []
for i, r in enumerate(rows):
    if n >= 400: break
    p = json.loads(r['payload_json'])
    plan = match_plan(p, catalogue)
    attempted += 1
    if isinstance(plan, str):
        reasons[plan] += 1; continue
    res = _replay(env, battle, plan, seed=i)
    if isinstance(res, str):
        reasons[res] += 1; continue
    n += 1
    st = battle.battle_state
    blue = int(st.players[0].crowns); red = int(st.players[1].crowns)
    tc = int(p['battle']['team']['crowns']); oc = int(p['battle']['opponent']['crowns'])
    if blue == tc and red == oc: crown_match += 1
    if (blue > red) == (tc > oc): winner_match += 1
    # duration & hp
    try:
        tick = int(st.tick)
        dur_err.append(abs(tick / 20.0 - p['replay']['duration']['timeline_seconds']))
        hp_blue = st.players[0].king_tower_hp if hasattr(st.players[0], 'king_tower_hp') else None
        rec_hp = p['battle']['team']['players'][0]['final_tower_hitpoints']['total']
        if hp_blue is not None:
            hp_err.append(abs(int(hp_blue) - int(rec_hp)))
    except Exception:
        pass
out = {
 'attempted': attempted, 'replayed_ok': n,
 'skip_reasons': dict(reasons),
 'crown_exact_share': round(crown_match / max(1, n), 4),
 'winner_direction_share': round(winner_match / max(1, n), 4),
 'duration_abs_err_p50': round(sorted(dur_err)[len(dur_err)//2], 2) if dur_err else None,
 'duration_abs_err_n': len(dur_err),
 'seconds': round(time.time() - t0, 1),
}
print(json.dumps(out, ensure_ascii=True))
json.dump(out, open('data/sim2real_replay_validation.json', 'w'), ensure_ascii=True, indent=1)
