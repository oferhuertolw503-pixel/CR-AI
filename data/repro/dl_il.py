import os, sys, time
from huggingface_hub import hf_hub_download
repo = 'VanguardX101/IL_Replay'
out = os.path.abspath('data/raw/il')
os.makedirs(out, exist_ok=True)
targets = [f'replays/part-{i:06d}.parquet' for i in range(1, 4)] + ['actions/part-000000.parquet']
for t in targets:
    local = os.path.join(out, os.path.basename(t.replace('/', '_')))
    if os.path.exists(local) and os.path.getsize(local) > 1000:
        print('skip', t, os.path.getsize(local)); continue
    t0 = time.time()
    p = hf_hub_download(repo_id=repo, filename=t, repo_type='dataset', local_dir=out)
    # normalise to flat name
    if p != local:
        os.replace(p, local)
    print('got', t, '->', local, os.path.getsize(local), 'bytes', round(time.time()-t0,1), 's', flush=True)
print('done')
