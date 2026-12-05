
import json, glob, collections, math
import pyarrow.parquet as pq
import numpy as np
import royalesim

FILES = ['data/raw/replays_part-000000.parquet'] + [f'data/raw/il/replays_part-00000{i}.parquet' for i in (1,2,3)]
rows = []
for p in FILES:
    with pq.ParquetFile(p) as f:
        for b in f.iter_batches(batch_size=1024, columns=['replay_tag','battle_type','game_mode','result','team_crowns','opponent_crowns','event_count','payload_json']):
            rows.extend(b.to_pylist())
b0 = royalesim.Battle(card_names=None, slot_of_k=[[0,1,2],[0,1,2]])
cats = json.loads(b0.catalogue_json())
def norm(s): return ''.join(ch for ch in s.lower() if ch.isalnum())
cost = {norm(r[0]): r[2] for r in cats}
def base_key(k):
    if not k: return None
    k = k.lower()
    for suf in ('-ev1','-ev2','-ev3','-hero','-hero1'):
        if k.endswith(suf): k = k[:-len(suf)]
    return k
def card_cost(k):
    bk = base_key(k)
    return cost.get(norm(bk)) if bk else None

durs = []; wins = collections.Counter(); durs_by_type = collections.defaultdict(list)
wins_by_type = collections.Counter(); n_by_type = collections.Counter()
spend = []; known = 0; total = 0; income_est = []
cycle_win = collections.defaultdict(lambda: [0,0])
avg_win = collections.defaultdict(lambda: [0,0])
dur_bins = collections.Counter()
zero_ev = 0
for r in rows:
    p = json.loads(r['payload_json'])
    d = p['replay']['duration']['timeline_seconds']
    bt = r['battle_type']
    durs.append(d); durs_by_type[bt].append(d); n_by_type[bt] += 1
    dur_bins[int(d // 30) * 30] += 1
    if r['result'] == 'victory': wins[bt] += 1
    team = p['battle']['team']['players'][0]
    evs = p.get('events') or []
    if not evs: zero_ev += 1
    cs = 0.0
    for e in evs:
        if e['side'] != 'team': continue
        total += 1
        c = card_cost(e['card_key'])
        if c is not None: known += 1; cs += c
    spend.append(cs)
    # theoretical elixir income model: 2.8 s/elixir in 0-120s, 1.4 in 120-180, 0.93 after 180 (triple assumed)
    def income(t):
        s = 0.0
        s += min(t, 120) / 2.8
        if t > 120: s += (min(t, 180) - 120) / 1.4
        if t > 180: s += (t - 180) / 0.9333
        return s
    income_est.append(income(d))
    cy = team.get('four_card_cycle_elixir')
    av = team.get('average_elixir')
    w = 1 if r['result'] == 'victory' else 0
    if cy:
        k = f'{cy:.1f}' if cy <= 10 else '>10'
        cycle_win[k][0] += w; cycle_win[k][1] += 1
    if av:
        k = '<3.0' if av < 3.0 else ('3.0-3.5' if av < 3.5 else ('3.5-4.0' if av < 4.0 else '>=4.0'))
        avg_win[k][0] += w; avg_win[k][1] += 1

def wilson(k, n, z=1.96):
    if n == 0: return (0,0,0)
    ph = k/n; d = 1+z*z/n; c = ph+z*z/(2*n); rr = z*math.sqrt(ph*(1-ph)/n + z*z/(4*n*n))
    return (round((c-rr)/d,4), round(ph,4), round((c+rr)/d,4))

out = {}
out['battle_type_n'] = dict(n_by_type)
out['battle_type_winrate'] = {k: {'n': n_by_type[k], 'win': wilson(wins[k], n_by_type[k])} for k in n_by_type}
out['duration_median_by_type'] = {k: round(float(np.median(v)),1) for k,v in durs_by_type.items()}
out['dur_hist_30s'] = {k: v for k,v in sorted(dur_bins.items())}
out['zero_event_battles'] = zero_ev
out['cost_coverage'] = round(known/max(1,total), 4)
out['elixir_spend_mean'] = round(float(np.mean(spend)),2)
out['elixir_income_model_mean'] = round(float(np.mean(income_est)),2)
out['elixir_utilization_median'] = round(float(np.median([s/i for s,i in zip(spend, income_est) if i>0])),3)
out['cycle_win'] = {k: {'n': v[1], 'win': wilson(v[0], v[1])} for k,v in sorted(cycle_win.items())}
out['avg_elixir_win'] = {k: {'n': v[1], 'win': wilson(v[0], v[1])} for k,v in avg_win.items()}
print(json.dumps(out, ensure_ascii=True)[:6000])
json.dump(out, open('data/analysis_replays2.json','w'), ensure_ascii=True, indent=1)
