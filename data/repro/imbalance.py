
import json, collections, math
import pyarrow.parquet as pq
import numpy as np

rows = []
with pq.ParquetFile('data/raw/replays_part-000000.parquet') as f:
    for b in f.iter_batches(batch_size=1024, columns=['payload_json']):
        rows.extend(b.to_pylist())
card_cnt = collections.Counter(); cell_cnt = collections.Counter(); pair_cnt = collections.Counter()
n_plays = 0; n_dec500 = 0; n_dec50 = 0; durs = []
per_side = collections.defaultdict(list)
for r in rows:
    p = json.loads(r['payload_json'])
    d = p['replay']['duration']['timeline_seconds']; durs.append(d)
    n_dec500 += int(d / 0.5); n_dec50 += int(d * 20)
    for e in (p.get('events') or []):
        if e.get('kind') != 'play_card' or not e.get('card_key'): continue
        n_plays += 1
        card_cnt[e['card_key']] += 1
        g = e['coordinates'].get('grid_cell_floor') or {}
        x, y = g.get('x'), g.get('y')
        if x is None: continue
        cell_cnt[(x, y)] += 1
        pair_cnt[(e['card_key'], x, y)] += 1
        per_side[(e['side'], e.get('card_key'))].append(e['replay_tick_20hz'])
def entropy(c):
    tot = sum(c.values()); return -sum(v/tot*math.log2(v/tot) for v in c.values())
tot = n_plays
srt = card_cnt.most_common()
play_srt = cell_cnt.most_common()
out = {
 'battles': len(rows), 'plays': n_plays,
 'play_events_per_battle': round(n_plays/len(rows), 2),
 'decisions_500ms_per_battle': round(n_dec500/len(rows), 1),
 'decisions_50ms_per_battle': round(n_dec50/len(rows), 1),
 'noop_share_500ms': round(1 - n_plays/n_dec500, 4),
 'noop_share_50ms': round(1 - n_plays/n_dec50, 4),
 'distinct_cards_played': len(card_cnt),
 'distinct_cells_played': len(cell_cnt),
 'distinct_card_cell_pairs': len(pair_cnt),
 'grid_cells_total': 576,
 'card_entropy_bits': round(entropy(card_cnt), 2),
 'card_entropy_max_bits': round(math.log2(len(card_cnt)), 2),
 'cell_entropy_bits': round(entropy(cell_cnt), 2),
 'top1_card_share': round(srt[0][1]/tot, 4),
 'top10_card_share': round(sum(v for _, v in srt[:10])/tot, 4),
 'top20_card_share': round(sum(v for _, v in srt[:20])/tot, 4),
 'top1_cell_share': round(play_srt[0][1]/tot, 4),
 'top10_cell_share': round(sum(v for _, v in play_srt[:10])/tot, 4),
 'top50_cell_share': round(sum(v for _, v in play_srt[:50])/tot, 4),
 'effective_actions_95pct': None,
 'top5_cells': [(f'{x},{y}', v) for (x,y),v in play_srt[:5]],
 'top10_cards': srt[:10],
}
cum = 0; k = 0
for _, v in pair_cnt.most_common():
    cum += v; k += 1
    if cum >= 0.5*tot: break
out['pairs_covering_50pct'] = k
cum = 0; k = 0
for _, v in pair_cnt.most_common():
    cum += v; k += 1
    if cum >= 0.95*tot: break
out['pairs_covering_95pct'] = k
out['pair_entropy_bits'] = round(entropy(pair_cnt), 2)

# power / CI helpers
from math import sqrt
def two_prop_n(p0, p1, alpha=0.05, power=0.8):
    z_a = 1.959963985; z_b = 0.8416212336
    return math.ceil(((z_a*sqrt(2*p0*(1-p0)) + z_b*sqrt(p0*(1-p0)+p1*(1-p1)))/(p1-p0))**2)
out['n_per_arm'] = {f'{p0}vs{p1}': two_prop_n(p0, p1) for p0, p1 in [(0.5,0.52),(0.5,0.55),(0.5,0.60),(0.5,0.65)]}
def wilson_hw(n, p=0.5, z=1.96):
    lo = (p + z*z/(2*n) - z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)))/(1+z*z/n)
    return round(p - lo, 4)
out['wilson_halfwidth'] = {n: wilson_hw(n) for n in (50, 100, 400, 1200, 5000)}
print(json.dumps(out, ensure_ascii=True)[:5000])
json.dump(out, open('data/action_imbalance.json','w'), ensure_ascii=True, indent=1)
