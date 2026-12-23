"""Print the local Q2 FY27 benchmark's selected management passages only.

This is offline diagnostic output. It does not load credentials or call a provider.
"""

from __future__ import annotations

import json
from pathlib import Path

from trust_analyst.core import build_transcript_index, read_json


ROOT = Path(__file__).resolve().parents[1]
manifest = read_json(ROOT / "sample" / "q2fy27_benchmark_manifest.json")
for transcript in manifest["transcripts"]:
    transcript["path"] = str(ROOT / transcript["path"])

index = build_transcript_index(manifest, selected_pages={"Q2FY27": {4}})
selected_management = [
    {key: passage[key] for key in ("id", "quarter", "filename", "page", "speaker", "management")}
    for passage in index["passages"]
    if passage["management"]
]
print(json.dumps(selected_management, indent=2))
