
import json, collections
import pyarrow.parquet as pq
import numpy as np

rows = []
for p in ['data/raw/replays_part-000000.parquet','data/raw/il/replays_part-000001.parquet']:
    with pq.ParquetFile(p) as f:
        for b in f.iter_batches(batch_size=1024, columns=['payload_json','result','battle_type']):
            rows.extend(b.to_pylist())

first_t = []; durs = []; plays = []
form_suffix = collections.Counter(); play_form_suffix = collections.Counter(); forms_at_play = collections.Counter()
max_dur = 0; atmax = 0
for r in rows:
    p = json.loads(r['payload_json'])
    d = p['replay']['duration']['timeline_seconds']; durs.append(d)
    evs = [e for e in (p.get('events') or [])]
    ts = [e['replay_tick_20hz'] / 20.0 for e in evs]
    if ts: first_t.append(min(ts))
    for e in evs: plays.append(e['replay_tick_20hz'] / 20.0)
    for c in p['battle']['team']['players'][0]['deck']:
        k = c['card_key']
        if k.endswith('-ev1') or k.endswith('-ev2') or k.endswith('-hero'): form_suffix['ev/hero'] += 1
        else: form_suffix['base'] += 1
    for e in evs:
        if e.get('kind') != 'play_card': continue
        k = e.get('card_key') or ''
        if k.endswith('-ev1') or k.endswith('-ev2') or k.endswith('-hero'): play_form_suffix['ev/hero'] += 1
        else: play_form_suffix['base'] += 1
        forms_at_play[e.get('form_at_play')] += 1
durs = np.array(durs); plays = np.array(plays)
out = {}
out['first_event_s'] = {'min': round(float(first_t and min(first_t)),2), 'p10': round(float(np.percentile(first_t,10)),2), 'median': round(float(np.median(first_t)),2)}
out['duration_max'] = float(durs.max()); out['n_at_max'] = int((durs > durs.max()-0.5).sum())
out['draws_at_max'] = int(sum(1 for r in rows if r['result']=='draw' and json.loads(r['payload_json'])['replay']['duration']['timeline_seconds'] > durs.max()-1))
# fine-grained rate: 10s buckets, alive-normalised
rate = {}
for lo in range(0, 320, 10):
    alive = int((durs > lo).sum())
    n = int(((plays >= lo) & (plays < lo+10)).sum())
    rate[lo] = round(n / max(alive,1) * 6, 2) if alive else None
out['rate_10s_per_battle_per_min'] = rate
out['deck_form_share'] = {k: round(v/sum(form_suffix.values()),4) for k,v in form_suffix.items()}
out['play_form_share'] = {k: round(v/sum(play_form_suffix.values()),4) for k,v in play_form_suffix.items()}
out['form_at_play'] = dict(forms_at_play)
print(json.dumps(out, ensure_ascii=True)[:5000])
