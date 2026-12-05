
import json, collections
import pyarrow.parquet as pq
import numpy as np
import royalesim

FILES = ['data/raw/replays_part-000000.parquet'] + [f'data/raw/il/replays_part-00000{i}.parquet' for i in (1,2,3)]
rows = []
for p in FILES:
    with pq.ParquetFile(p) as f:
        for b in f.iter_batches(batch_size=1024, columns=['replay_tag','battle_type','result','payload_json']):
            rows.extend(b.to_pylist())
b0 = royalesim.Battle(card_names=None, slot_of_k=[[0,1,2],[0,1,2]])
cats = json.loads(b0.catalogue_json())
def norm(s): return ''.join(ch for ch in s.lower() if ch.isalnum())
cat_names = {norm(r[0]): r for r in cats}
def base_key(k):
    if not k: return None
    k = k.lower()
    for suf in ('-ev1','-ev2','-ev3','-hero','-hero1'):
        if k.endswith(suf): k = k[:-len(suf)]
    return k

durs = []; plays_at = []  # (t, side)
missing = collections.Counter(); total_plays = 0; mapped = 0
deck_cards = collections.Counter(); deck_cards_missing = collections.Counter()
exact = collections.Counter()
for r in rows:
    p = json.loads(r['payload_json'])
    d = p['replay']['duration']['timeline_seconds']; durs.append(d)
    exact[round(d, 2)] += 1
    evs = p.get('events') or []
    for e in evs:
        total_plays += 1
        bk = base_key(e.get('card_key'))
        if bk and norm(bk) in cat_names: mapped += 1
        elif bk: missing[bk] += 1
        plays_at.append((e['replay_tick_20hz'] / 20.0, e['side']))
    for side in ('team', 'opponent'):
        for c in p['battle'][side]['players'][0]['deck']:
            bk = base_key(c['card_key'])
            if bk: deck_cards[bk] += 1
            if bk and norm(bk) not in cat_names: deck_cards_missing[bk] += 1
durs = np.array(durs)
# alive-normalised rate per 30s bucket
buckets = np.arange(0, 330, 30)
rate = {}
for lo in buckets:
    hi = lo + 30
    alive = int((durs > lo).sum())
    n = sum(1 for t, s in plays_at if lo <= t < hi)
    rate[int(lo)] = {'alive': alive, 'plays': n, 'per_battle_per_min': round(n / max(alive, 1) * (60 / 30), 3)}
base = rate[0]['per_battle_per_min']
out = {}
out['phase_rate'] = rate
out['multiplier_vs_first30s'] = {k: round(v['per_battle_per_min'] / base, 2) for k, v in rate.items()}
out['exact_duration_top'] = exact.most_common(8)
out['durs_near'] = {'180+-1': int(((durs > 179) & (durs < 181)).sum()), '300+-1': int(((durs > 299) & (durs < 301)).sum()), 'max': float(durs.max())}
out['engine_card_coverage_plays'] = round(mapped / max(total_plays, 1), 4)
out['missing_cards_top25'] = missing.most_common(25)
out['missing_card_play_share_top'] = {k: round(v / max(total_plays,1), 4) for k, v in missing.most_common(10)}
out['engine_card_coverage_decks'] = round((sum(deck_cards.values()) - sum(deck_cards_missing.values())) / max(sum(deck_cards.values()),1), 4)
out['deck_missing_top15'] = deck_cards_missing.most_common(15)
print(json.dumps(out, ensure_ascii=True)[:7000])
json.dump(out, open('data/analysis_replays3.json','w'), ensure_ascii=True, indent=1)
