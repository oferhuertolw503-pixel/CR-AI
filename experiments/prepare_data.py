r"""下载复现 e4 所需的 IL_Replay 分片（幂等）。

用法：.venv\Scripts\python.exe experiments\prepare_data.py
下载到 data/raw/（已在 .gitignore 中）；已存在的文件跳过。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "VanguardX101/IL_Replay"
TARGETS = {
    "replays/part-000000.parquet": ROOT / "data/raw/replays_part-000000.parquet",
    "replays/part-000001.parquet": ROOT / "data/raw/il/replays_part-000001.parquet",
    "replays/part-000002.parquet": ROOT / "data/raw/il/replays_part-000002.parquet",
    "replays/part-000003.parquet": ROOT / "data/raw/il/replays_part-000003.parquet",
}
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"


def main() -> int:
    missing = {k: v for k, v in TARGETS.items() if not v.exists()}
    for path in TARGETS.values():
        path.parent.mkdir(parents=True, exist_ok=True)
    if not missing:
        print("all shards present:", len(TARGETS))
        return 0
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        print("huggingface_hub not installed; run: pip install huggingface_hub", file=sys.stderr)
        return 1
    for remote, local in missing.items():
        print(f"downloading {remote} -> {local.relative_to(ROOT)}", flush=True)
        got = hf_hub_download(repo_id=REPO, repo_type="dataset", filename=remote)
        local.write_bytes(Path(got).read_bytes())
    print("done:", len(missing), "downloaded,", len(TARGETS) - len(missing), "already present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
