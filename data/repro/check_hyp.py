
import json, collections, hashlib
import pyarrow.parquet as pq
import numpy as np

rows = []
for p in ['data/raw/replays_part-000000.parquet'] + [f'data/raw/il/replays_part-00000{i}.parquet' for i in (1,2,3)]:
    with pq.ParquetFile(p) as f:
        for b in f.iter_batches(batch_size=1024, columns=['replay_tag','result','team_crowns','opponent_crowns','payload_json']):
            rows.extend(b.to_pylist())
h = collections.Counter(); drawn = collections.Counter(); evo_slots = collections.Counter()
needle = collections.defaultdict(int)
for r in rows:
    p = json.loads(r['payload_json'])
    t = p['battle']['team']['players'][0]; o = p['battle']['opponent']['players'][0]
    key = hashlib.md5(json.dumps({
        'd': p['replay']['duration']['timeline_seconds'],
        'a': sorted(c['card_key'] for c in t['deck']),
        'b': sorted(c['card_key'] for c in o['deck']),
        'tc': p['battle']['team']['crowns'], 'oc': p['battle']['opponent']['crowns'],
        'lt': round(t['elixir_leaked'], 2), 'lo': round(o['elixir_leaked'], 2),
    }, sort_keys=True).encode()).hexdigest()
    h[key] += 1
    if r['result'] == 'draw': drawn[(r['team_crowns'], r['opponent_crowns'], p['replay']['duration']['display_label'])] += 1
    n_ev = sum(1 for c in t['deck'] if c['card_key'].endswith('-ev1') or c['card_key'].endswith('-ev2'))
    evo_slots[n_ev] += 1
    for c in t['deck'] + o['deck']:
        needle[c['card_key']] += 1
vals = np.array(list(h.values()))
out = {}
out['n_battles'] = len(rows)
out['dup_pairs'] = int((vals > 1).sum())
out['dup_row_share'] = round(float((vals[vals>1] - 1).sum() / len(rows)), 4)
out['draw_examples'] = {f'{k}': v for k, v in drawn.most_common(6)}
out['evo_slots_per_deck'] = dict(sorted(evo_slots.items()))
# card usage concentration
tot_slots = sum(needle.values())
srt = needle.most_common()
cum = 0; card80 = 0
for k, v in srt:
    cum += v
    card80 += 1
    if cum >= 0.8 * tot_slots: break
out['distinct_card_keys'] = len(srt)
out['cards_covering_80pct'] = card80
out['top1_card_share'] = round(srt[0][1] / tot_slots, 4)
out['top10_card_share'] = round(sum(v for _, v in srt[:10]) / tot_slots, 4)
out['top30_card_share'] = round(sum(v for _, v in srt[:30]) / tot_slots, 4)
print(json.dumps(out, ensure_ascii=True)[:3000])