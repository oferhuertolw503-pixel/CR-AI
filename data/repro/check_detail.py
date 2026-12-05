
import json, collections
import pyarrow.parquet as pq
import numpy as np
from royaleimitate.replays import CARD_NAMES, base_key

rows = []
for p in ['data/raw/replays_part-000000.parquet']:
    with pq.ParquetFile(p) as f:
        for b in f.iter_batches(batch_size=1024, columns=['payload_json']):
            rows.extend(b.to_pylist())

# 1) play-not-in-deck examples
shown = 0
for r in rows:
    p = json.loads(r['payload_json'])
    for side in ('team', 'opponent'):
        deck = [c['card_key'] for c in p['battle'][side]['players'][0]['deck']]
        deck_b = set(base_key(k) for k in deck)
        plays = [e['card_key'] for e in (p.get('events') or []) if e['side'] == side and e.get('kind') == 'play_card' and e.get('card_key')]
        bad = [x for x in plays if base_key(x) not in deck_b]
        if bad and shown < 4:
            shown += 1
            print('SIDE', side, 'extra plays:', collections.Counter(bad).most_common())
            print(' deck:', sorted(deck))
            print(' distinct plays:', sorted(set(plays)))
            print(' deck len', len(deck))
print()

# 2) duration 184.55 investigation
cnt = 0; labels = collections.Counter(); lastt = []
for r in rows:
    p = json.loads(r['payload_json'])
    d = p['replay']['duration']['timeline_seconds']
    if abs(d - 184.55) < 0.001:
        cnt += 1
        labels[p['replay']['duration'].get('display_label')] += 1
        evs = p.get('events') or []
        lastt.append(max([e['replay_tick_20hz'] / 20.0 for e in evs], default=0))
print('184.55 rows', cnt, 'labels', labels.most_common(5))
print('last event for 184.55: median', float(np.median(lastt)), 'p90', float(np.percentile(lastt, 90)), 'max', max(lastt))
# all durations: display label vs timeline mapping
pairs = collections.Counter()
for r in rows[:2000]:
    p = json.loads(r['payload_json'])
    dd = p['replay']['duration']
    pairs[(dd.get('display_label'), round(dd['timeline_seconds'], 2))] += 1
print('label->timeline top:', pairs.most_common(8))
