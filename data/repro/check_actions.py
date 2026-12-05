
import json, collections
import pyarrow.parquet as pq
import numpy as np

act = pq.read_table('data/raw/il/actions_part-000000.parquet').to_pylist()
rep = pq.read_table('data/raw/replays_part-000000.parquet', columns=['replay_tag','event_count']).to_pylist()
print('actions rows', len(act), 'unique tags', len({a['replay_tag'] for a in act}))
print('replays rows', len(rep), 'unique tags', len({r['replay_tag'] for r in rep}))
atags = {a['replay_tag'] for a in act}; rtags = {r['replay_tag'] for r in rep}
print('overlap tags', len(atags & rtags))
err = [abs(a['time_seconds'] - a['replay_tick_20hz']/20.0) for a in act[:200000]]
print('tick/time max err', max(err), 'share exact', round(sum(1 for e in err if e < 1e-6)/len(err), 4))
print('tick min/max', min(a['replay_tick_20hz'] for a in act), max(a['replay_tick_20hz'] for a in act))
print('kinds', dict(collections.Counter(a['kind'] for a in act)))
print('sides', dict(collections.Counter(a['side'] for a in act)))
gx = [a['grid_x'] for a in act if a['grid_x'] is not None]; gy = [a['grid_y'] for a in act if a['grid_y'] is not None]
print('grid_x range', min(gx), max(gx), 'grid_y range', min(gy), max(gy), 'none coords', sum(1 for a in act if a['grid_x'] is None))
print('out of bounds x', sum(1 for v in gx if v < 0 or v > 17), 'y', sum(1 for v in gy if v < 0 or v > 31))
# per-tag counts vs replay event_count on overlap
cnt = collections.Counter(a['replay_tag'] for a in act)
ec = {r['replay_tag']: r['event_count'] for r in rep}
ov = [(cnt[t], ec[t]) for t in atags & rtags]
if ov:
    diffs = [c - e for c, e in ov]
    print('overlap n', len(ov), 'mean action rows', round(np.mean([c for c,_ in ov]),2), 'mean event_count', round(np.mean([e for _,e in ov]),2), 'equal share', round(sum(1 for d in diffs if d==0)/len(ov),4))
else:
    print('no overlap between shards (independent sharding)')
# actions per battle distribution overall
vals = list(cnt.values())
print('actions/battle: mean', round(float(np.mean(vals)),2), 'p50', float(np.median(vals)), 'min', min(vals), 'max', max(vals))
# grid cell usage concentration
cells = collections.Counter((a['grid_x'], a['grid_y']) for a in act if a['grid_x'] is not None)
print('distinct cells used', len(cells), 'top5', cells.most_common(5))
