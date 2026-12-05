
import json, collections
import pyarrow.parquet as pq
import numpy as np
import royalesim
from royaleimitate.replays import CARD_NAMES, base_key

b0 = royalesim.Battle(card_names=None, slot_of_k=[[0,1,2],[0,1,2]])
cats = json.loads(b0.catalogue_json())
cost = {r[0]: r[2] for r in cats}
rows = []
for p in ['data/raw/replays_part-000000.parquet','data/raw/il/replays_part-000001.parquet']:
    with pq.ParquetFile(p) as f:
        for b in f.iter_batches(batch_size=1024, columns=['payload_json']):
            rows.extend(b.to_pylist())
durs = []; elix = []
for r in rows:
    p = json.loads(r['payload_json'])
    d = p['replay']['duration']['timeline_seconds']; durs.append(d)
    for e in (p.get('events') or []):
        if e.get('kind') != 'play_card': continue
        eng = CARD_NAMES.get(base_key(e['card_key'] or ''))
        c = cost.get(eng) if eng else None
        if c: elix.append((e['replay_tick_20hz']/20.0, c))
durs = np.array(durs); elix_arr = np.array(elix)
out = {'n_battles': int(durs.size), 'n_plays_costed': int(elix_arr.shape[0])}
rate = {}
for lo in range(0, 320, 10):
    alive = int((durs > lo).sum())
    m = (elix_arr[:,0] >= lo) & (elix_arr[:,0] < lo+10)
    spent = float(elix_arr[m,1].sum())
    rate[lo] = round(spent / max(alive,1) * 6, 2)
out['elixir_per_min_per_battle_10s'] = rate
# first play offset estimate: distribution of min event time
first = []
for r in rows:
    p = json.loads(r['payload_json'])
    ts = [e['replay_tick_20hz']/20.0 for e in (p.get('events') or [])]
    if ts: first.append(min(ts))
out['first_event_p50'] = round(float(np.median(first)),2)
# overtime battles: time from 184.55 to last event
ot = []
for r in rows:
    p = json.loads(r['payload_json'])
    d = p['replay']['duration']['timeline_seconds']
    if d > 190:
        ts = [e['replay_tick_20hz']/20.0 for e in (p.get('events') or [])]
        if ts: ot.append(max(ts) - 184.55)
out['overtime_span_p50'] = round(float(np.median(ot)),1) if ot else None
out['overtime_span_max'] = round(float(np.max(ot)),1) if ot else None
out['n_overtime'] = len(ot)
print(json.dumps(out, ensure_ascii=True)[:4000])
