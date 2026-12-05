
import json, collections, time
import pyarrow.parquet as pq
from royalegym import make_env
from royaleimitate.replays import _battle_env, match_plan, _replay

t0 = time.time()
env = make_env()
battle = _battle_env(env)
catalogue = frozenset(card.name for card in battle.engine.cards())
print('catalogue', len(catalogue))
rows = []
with pq.ParquetFile('data/raw/replays_part-000000.parquet') as f:
    for b in f.iter_batches(batch_size=64, columns=['payload_json']):
        rows.extend(b.to_pylist())
        if len(rows) >= 400: break
reasons = collections.Counter()
crown_match = 0; crown_tot = 0; diffs = []
ok = 0
for i, r in enumerate(rows):
    if ok >= 250: break
    p = json.loads(r['payload_json'])
    plan = match_plan(p, catalogue)
    if isinstance(plan, str):
        reasons[plan] += 1
        continue
    res = _replay(env, battle, plan, seed=i)
    if isinstance(res, str):
        reasons[res] += 1
        continue
    ok += 1
    st = battle.battle_state
    try:
        blue = st.players[0].crowns; red = st.players[1].crowns
    except Exception:
        blue = getattr(st, 'crowns_blue', None); red = getattr(st, 'crowns_red', None)
    rec_t = p['battle']['team']['crowns']; rec_o = p['battle']['opponent']['crowns']
    crown_tot += 1
    diffs.append((int(blue) - int(rec_t), int(red) - int(rec_o)))
    if int(blue) == int(rec_t) and int(red) == int(rec_o):
        crown_match += 1
out = {'replayed_ok': ok, 'skip_reasons': dict(reasons), 'crown_exact_match': crown_match,
       'crown_exact_share': round(crown_match / max(1, crown_tot), 4), 'n_compared': crown_tot,
       'crown_diff_mean': [round(sum(d[0] for d in diffs)/max(1,len(diffs)),3), round(sum(d[1] for d in diffs)/max(1,len(diffs)),3)],
       'seconds': round(time.time()-t0, 1)}
print(json.dumps(out, ensure_ascii=True))
