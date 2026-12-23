"""One user-confirmed, JSON-first Q2 FY27 provider benchmark.

The script asks for a key with getpass, makes one request at most, and writes
the same attributable JSON run workspace used by the dashboard. It is not a
full-corpus discovery or release test.
"""

from __future__ import annotations

import argparse
import getpass
import json
from pathlib import Path

from trust_analyst.core import build_transcript_index, read_json
from trust_analyst.providers import (
    DiscoveryScope,
    GeminiProvider,
    OpenAICompatibleProvider,
    make_packet,
    new_provider_run_id,
    save_provider_run,
    validate_model_records,
)


ROOT = Path(__file__).resolve().parents[1]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run one explicit Q2 FY27 page-4 provider benchmark.")
    parser.add_argument("--provider", choices=("openai", "gemini"), default="openai")
    parser.add_argument("--model", required=True, help="Model ID confirmed for your own account")
    parser.add_argument("--base-url", default="https://api.openai.com/v1", help="OpenAI-compatible endpoint")
    parser.add_argument("--out", default="workspace/provider_runs", help="Run-artifact parent folder")
    parser.add_argument("--input-usd-per-million", type=float)
    parser.add_argument("--output-usd-per-million", type=float)
    parser.add_argument("--estimate-guard-usd", type=float, default=0.25)
    parser.add_argument("--confirm", choices=("SEND",), required=True, help="Type SEND to permit one provider request")
    return parser


def main() -> int:
    args = _parser().parse_args()
    if (args.input_usd_per_million is None) != (args.output_usd_per_million is None):
        raise SystemExit("Provide both token rates or neither.")
    manifest = read_json(ROOT / "sample" / "q2fy27_benchmark_manifest.json")
    for transcript in manifest["transcripts"]:
        transcript["path"] = str(ROOT / transcript["path"])
    index = build_transcript_index(manifest, selected_pages={"Q2FY27": {4}})
    source_ids = tuple(row["id"] for row in index["passages"] if row["management"])
    rows, packet = make_packet(index, source_ids)
    scope = DiscoveryScope(
        provider=args.provider,
        model=args.model,
        source_ids=source_ids,
        base_url=args.base_url if args.provider == "openai" else None,
        input_usd_per_million_tokens=args.input_usd_per_million,
        output_usd_per_million_tokens=args.output_usd_per_million,
        estimate_guard_usd=args.estimate_guard_usd,
    )
    scope.validate(packet)
    estimate = scope.cost_estimate(packet)
    if estimate["available"] and not estimate["within_estimate_guard"]:
        raise SystemExit("The estimate exceeds your guard; no provider request was made.")
    api_key = getpass.getpass("API key (hidden; never saved): ").strip()
    if not api_key:
        raise SystemExit("No key entered; no provider request was made.")
    run_id = new_provider_run_id()
    provider = OpenAICompatibleProvider() if args.provider == "openai" else GeminiProvider()
    try:
        response = provider.discover(scope, packet, api_key)
        accepted, rejected, checks = validate_model_records(index, scope, response.raw_text, run_id)
        run_dir = save_provider_run(args.out, index, scope, rows, packet, response, accepted, rejected, checks, run_id=run_id)
    except Exception as exc:
        run_dir = save_provider_run(args.out, index, scope, rows, packet, None, [], [], [], error=exc, run_id=run_id)
        print(json.dumps({"run_dir": str(run_dir), "status": "request_failed", "error_type": type(exc).__name__}))
        return 1
    print(json.dumps({
        "run_dir": str(run_dir), "status": "completed_unreviewed",
        "accepted_count": len(accepted), "rejected_count": len(rejected), "usage": response.usage,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
