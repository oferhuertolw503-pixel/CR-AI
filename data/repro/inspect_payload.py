import json, pyarrow.parquet as pq
t = pq.read_table('data/raw/replays_part-000000.parquet')
d = t.to_pylist()
print('n rows', len(d))
r = d[0]
for k, v in r.items():
    if k == 'payload_json':
        continue
    print(k, '=', repr(v)[:120])
p = json.loads(r['payload_json'])
print('\nTOP KEYS:', list(p.keys()))
def walk(o, prefix='', depth=0):
    if depth > 2: return
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                print(prefix + k + ':', type(v).__name__, 'len', len(v))
                walk(v, prefix + '  ', depth + 1)
            else:
                print(prefix + k + '=', repr(v)[:100])
    elif isinstance(o, list) and o:
        walk(o[0], prefix + '[0].', depth + 1)
walk(p)
print('\n--- battle ---')
print(json.dumps(p.get('battle'), ensure_ascii=True)[:1200])
print('\n--- first event ---')
ev = p.get('events')
if ev: print(json.dumps(ev[0], ensure_ascii=True)[:900])
print('\n--- replay ---')
print(json.dumps(p.get('replay'), ensure_ascii=True)[:800])
