"""Command-line entry point for the offline Trust Analyst workflow."""

from __future__ import annotations

import argparse
from pathlib import Path

from .core import (
    EvidenceError,
    apply_dispositions,
    build_review_report,
    build_workspace,
    export_markdown,
    load_curated_demo,
    read_json,
    write_json,
)


def _write_workspace(workspace: Path, payload: dict) -> None:
    workspace.mkdir(parents=True, exist_ok=True)
    write_json(workspace / "transcript_index.json", payload["index"])
    write_json(workspace / "candidate_queue.json", {"queue": payload["queue"], "coverage": payload["coverage"]})
    write_json(workspace / "evidence_status.json", payload["coverage"])


def command_demo(args: argparse.Namespace) -> None:
    report, queue = load_curated_demo()
    report["candidate_queue"] = queue
    destination = Path(args.out)
    destination.mkdir(parents=True, exist_ok=True)
    write_json(destination / "review_report.json", report)
    (destination / "review_report.md").write_text(export_markdown(report), encoding="utf-8")
    print(f"Wrote curated demo export to {destination}")


def command_index(args: argparse.Namespace) -> None:
    payload = build_workspace(read_json(args.manifest))
    _write_workspace(Path(args.workspace), payload)
    print("Indexed transcripts and created rule-based review candidates. No trust score was produced.")


def command_review(args: argparse.Namespace) -> None:
    workspace = Path(args.workspace)
    index = read_json(workspace / "transcript_index.json")
    queue_document = read_json(workspace / "candidate_queue.json")
    queue = apply_dispositions(index, queue_document["queue"], read_json(args.dispositions))
    report = build_review_report(index, queue)
    write_json(workspace / "candidate_queue.json", {"queue": queue, "coverage": report["coverage"]})
    write_json(workspace / "review_report.json", report)
    (workspace / "review_report.md").write_text(export_markdown(report), encoding="utf-8")
    print("Applied dispositions and exported a human-review report. Completeness remains not established.")


def command_export(args: argparse.Namespace) -> None:
    workspace = Path(args.workspace)
    report_path = workspace / "review_report.json"
    if not report_path.exists():
        index = read_json(workspace / "transcript_index.json")
        queue = read_json(workspace / "candidate_queue.json")["queue"]
        report = build_review_report(index, queue)
    else:
        report = read_json(report_path)
    destination = Path(args.out)
    destination.mkdir(parents=True, exist_ok=True)
    write_json(destination / "review_report.json", report)
    (destination / "review_report.md").write_text(export_markdown(report), encoding="utf-8")
    print(f"Wrote export to {destination}")


def parser() -> argparse.ArgumentParser:
    app = argparse.ArgumentParser(description="Offline-first transcript evidence review")
    commands = app.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Export the curated Infosys v2 demonstration")
    demo.add_argument("--out", default="workspace/demo_export")
    demo.set_defaults(handler=command_demo)
    index = commands.add_parser("index", help="Index explicit transcript mappings and generate review candidates")
    index.add_argument("--manifest", required=True, help="JSON manifest with company, transcript paths, and management speakers")
    index.add_argument("--workspace", required=True)
    index.set_defaults(handler=command_index)
    review = commands.add_parser("review", help="Validate citations, apply human dispositions, and export a review report")
    review.add_argument("--workspace", required=True)
    review.add_argument("--dispositions", required=True)
    review.set_defaults(handler=command_review)
    export = commands.add_parser("export", help="Export the current human-review report as JSON and Markdown")
    export.add_argument("--workspace", required=True)
    export.add_argument("--out", required=True)
    export.set_defaults(handler=command_export)
    return app


def main() -> None:
    args = parser().parse_args()
    try:
        args.handler(args)
    except (EvidenceError, FileNotFoundError, ValueError) as exc:
        raise SystemExit(f"Input rejected: {exc}") from exc


if __name__ == "__main__":
    main()
