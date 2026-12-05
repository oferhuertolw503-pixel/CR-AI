
import json, collections
import pyarrow.parquet as pq
import numpy as np
import royalesim
from royaleimitate.replays import CARD_NAMES, base_key, deal_order

FILES = ['data/raw/replays_part-000000.parquet'] + [f'data/raw/il/replays_part-00000{i}.parquet' for i in (1,2,3)]
rows = []
for p in FILES:
    with pq.ParquetFile(p) as f:
        for b in f.iter_batches(batch_size=1024, columns=['replay_tag','battle_type','result','payload_json']):
            rows.extend(b.to_pylist())
b0 = royalesim.Battle(card_names=None, slot_of_k=[[0,1,2],[0,1,2]])
cats = json.loads(b0.catalogue_json())
cost_by_engine = {r[0]: r[2] for r in cats}
engine_names = set(cost_by_engine)

keys = collections.Counter(); unmapped_keys = collections.Counter()
n_unknown_card_match = 0; n_deal_fail = 0; n_ok = 0; n_play_not_in_deck = 0
spend = []; incomes = []; durs = []
ability_plays = 0; play_events = 0
delta_last_event = []
dur_counter = collections.Counter()
for r in rows:
    p = json.loads(r['payload_json'])
    d = p['replay']['duration']['timeline_seconds']; durs.append(d); dur_counter[d] += 1
    evs = p.get('events') or []
    last_t = max([e['replay_tick_20hz'] / 20.0 for e in evs], default=0)
    delta_last_event.append(round(d - last_t, 2))
    sides = {}
    ok = True
    for side in ('team', 'opponent'):
        deck_raw = [c['card_key'] for c in p['battle'][side]['players'][0]['deck']]
        deck = []
        for k in deck_raw:
            bk = base_key(k); keys[bk] += 1
            eng = CARD_NAMES.get(bk)
            if eng is None:
                unmapped_keys[bk] += 1
            deck.append(eng)
        plays = [e['card_key'] for e in evs if e['side'] == side and e.get('kind') == 'play_card' and e.get('card_key')]
        sides[side] = (deck_raw, deck, plays)
    for side, (deck_raw, deck, plays) in sides.items():
        if any(x is None for x in deck) or any(x not in engine_names for x in deck if x):
            ok = False
        plays_base = [CARD_NAMES.get(base_key(x)) for x in plays if x]
        if any(x is None for x in plays_base) or any(x not in [dd for dd in deck if dd] for x in plays_base if x):
            ok = False
            n_play_not_in_deck += 1
    if not ok:
        n_unknown_card_match += 1
    else:
        failed = False
        for side in ('team', 'opponent'):
            deck = [x for x in sides[side][1] if x]
            plays = [CARD_NAMES.get(base_key(x)) for x in sides[side][2]]
            plays = [x for x in plays if x]
            if len(deck) != 8:
                failed = True; break
            order = deal_order(deck, plays)
            if order is None:
                failed = True; break
        if failed: n_deal_fail += 1
        else: n_ok += 1
    # elixir spend on team side using mapping
    cs = 0.0
    for e in evs:
        if e.get('kind') == 'play_card': play_events += 1
        else: ability_plays += 1
        if e['side'] != 'team' or e.get('kind') != 'play_card': continue
        eng = CARD_NAMES.get(base_key(e['card_key']))
        c = cost_by_engine.get(eng) if eng else None
        if c is not None: cs += c
    spend.append(cs)
    def income(t):
        s = min(t, 120) / 2.8
        if t > 120: s += (min(t, 180) - 120) / 1.4
        if t > 180: s += (t - 180) / 0.9333
        return s
    incomes.append(income(d))

out = {}
out['n'] = len(rows)
out['mapping_entries'] = len(CARD_NAMES)
out['distinct_dataset_card_keys'] = len(keys)
out['unmapped_distinct_keys'] = len(unmapped_keys)
out['unmapped_top20'] = unmapped_keys.most_common(20)
out['match_unknown_or_bad_card'] = n_unknown_card_match
out['match_deal_order_fail'] = n_deal_fail
out['match_replayable_full'] = n_ok
out['replayable_share'] = round(n_ok / len(rows), 4)
out['play_not_in_deck_count'] = n_play_not_in_deck
out['duration_top5'] = dur_counter.most_common(5)
out['delta_last_event_vs_duration'] = {
    'median': float(np.median(delta_last_event)),
    'p10': float(np.percentile(delta_last_event, 10)),
    'p90': float(np.percentile(delta_last_event, 90)),
    'share_gt_3s': round(sum(1 for x in delta_last_event if x > 3) / len(delta_last_event), 3),
    'share_lt_0': round(sum(1 for x in delta_last_event if x < -0.01) / len(delta_last_event), 4),
}
out['duration_184_55_share'] = round(dur_counter[184.55] / len(rows), 4)
out['elixir_spend_mean'] = round(float(np.mean(spend)), 2)
out['elixir_income_mean'] = round(float(np.mean(incomes)), 2)
out['elixir_util_median'] = round(float(np.median([s / i for s, i in zip(spend, incomes) if i > 0])), 3)
out['explosive_check_play_events'] = play_events
out['ability_events'] = ability_plays
print(json.dumps(out, ensure_ascii=True)[:6000])
json.dump(out, open('data/analysis_replays4.json','w'), ensure_ascii=True, indent=1)