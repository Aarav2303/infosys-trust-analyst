"""Offline-first evidence indexing, candidate review, and export helpers.

This module intentionally does not call a model provider. New transcripts create
review candidates only; a human must review and disposition them before export.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

import pymupdf


ACTIONS = {"tracked", "merged", "investigated", "excluded"}
MATERIALITY_BLOCKERS = {"high", "medium", "unknown"}
VERDICTS = {"Delivered", "Delivered / Raised", "Delayed", "Failed", "In Progress", "Outcome unverified"}
OUTCOME_VERDICTS = {"Delivered", "Delivered / Raised", "Delayed", "Failed"}
SIGNALS = {
    "commitment": r"\b(?:guidance|target|plan(?:s|ned)? to|commit(?:ment|ted)?|will)\b",
    "projection": r"\b(?:expect(?:s|ed)? to|outlook|next (?:fiscal|financial) year|ramp)\b",
    "revision": r"\b(?:revis(?:e|ed|ing)|raise[ds]?|lower(?:ed|ing)?|narrow(?:ed|ing)?)\b",
    "reported_actual": r"\b(?:grew|revenue|margin|cash flow|completed|hired|onboarded)\b",
    "risk": r"\b(?:pricing|competitive|pressure|headwind|softer|uncertainty)\b",
}
SPEAKER_LABEL = re.compile(r"^[A-Z][A-Za-z.'’-]+(?:\s+[A-Z][A-Za-z.'’-]+){0,4}:?$")


class EvidenceError(ValueError):
    """Raised when a citation or review record is not publishable."""


def normalise(value: str) -> str:
    value = unicodedata.normalize("NFC", value or "")
    return " ".join(value.split())


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: str | Path, value: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _speaker_segments(
    page_text: str, management_speakers: set[str], prior_speaker: str | None = None
) -> tuple[list[tuple[str, str, bool]], str | None]:
    """Split one page and carry an already-labelled speaker onto a continuation page.

    Transcript PDFs often put a speaker label at the end of one page and continue
    the remarks on the next page. Carrying the label preserves the original
    attribution; a carried analyst remains non-management because membership is
    still checked against the explicit manifest.
    """
    parts: list[tuple[str, str, bool]] = []
    speaker = prior_speaker
    lines: list[str] = []

    def flush() -> None:
        if speaker and lines:
            text = normalise(" ".join(lines))
            if text:
                parts.append((speaker, text, speaker in management_speakers))
        lines.clear()

    raw_lines = [normalise(raw_line) for raw_line in page_text.splitlines()]
    line_number = 0
    while line_number < len(raw_lines):
        line = raw_lines[line_number]
        if not line or line.lower().startswith("external document"):
            line_number += 1
            continue
        header_line = line
        # Some PDF extractors split a short, colon-less name across two lines.
        if not SPEAKER_LABEL.fullmatch(header_line) and line_number + 1 < len(raw_lines):
            joined_header = normalise(f"{line} {raw_lines[line_number + 1]}")
            if SPEAKER_LABEL.fullmatch(joined_header):
                header_line = joined_header
                line_number += 1
        candidate = header_line.rstrip(":")
        if SPEAKER_LABEL.fullmatch(header_line) and candidate not in {"ANALYSTS", "CORPORATE PARTICIPANTS"}:
            flush()
            speaker = candidate
        elif speaker:
            lines.append(line)
        line_number += 1
    flush()
    return parts, speaker


def build_transcript_index(
    manifest: dict[str, Any], selected_pages: dict[str, set[int]] | None = None
) -> dict[str, Any]:
    """Index explicit mappings, optionally retaining only explicitly selected pages.

    Page filtering is useful for an opt-in provider packet: the local PDF is still
    identified and hashed, but only those pages are exposed in the resulting index.
    """
    company = str(manifest.get("company", "")).strip()
    transcripts = manifest.get("transcripts")
    if not company:
        raise EvidenceError("Input manifest needs a company name")
    if not isinstance(transcripts, list) or not transcripts:
        raise EvidenceError("Input manifest needs at least one transcript mapping")

    passages: list[dict[str, Any]] = []
    inventory: list[dict[str, Any]] = []
    for item in transcripts:
        if not isinstance(item, dict):
            raise EvidenceError("Each transcript mapping must be an object")
        quarter = str(item.get("quarter", "")).strip()
        source_path = Path(str(item.get("path", ""))).expanduser()
        speakers = {normalise(name) for name in item.get("management_speakers", []) if normalise(name)}
        if not quarter or not source_path.is_file():
            raise EvidenceError("Each transcript needs an existing path and an explicit quarter")
        if not speakers:
            raise EvidenceError(f"{quarter}: list management_speakers before indexing")

        with pymupdf.open(source_path) as document:
            carried_speaker: str | None = None
            inventory.append({
                "quarter": quarter,
                "filename": source_path.name,
                "pages": len(document),
                "sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
            })
            for page_number, page in enumerate(document, start=1):
                allowed_pages = selected_pages.get(quarter) if selected_pages else None
                segments, carried_speaker = _speaker_segments(
                    page.get_text("text"), speakers, carried_speaker
                )
                # Scan preceding pages for a genuine speaker hand-off, but retain
                # only the page(s) the caller selected for indexing or export.
                if allowed_pages is not None and page_number not in allowed_pages:
                    continue
                for turn_number, (speaker, text, management) in enumerate(segments, start=1):
                    passages.append({
                        "id": f"{quarter}:{page_number}:{turn_number}",
                        "quarter": quarter,
                        "filename": source_path.name,
                        "page": page_number,
                        "speaker": speaker,
                        "management": management,
                        "text": text,
                    })
    return {
        "schema_version": 1,
        "company": company,
        "source_scope": "Earnings-call transcripts only",
        "independent_corroboration": False,
        "inventory": inventory,
        "passages": passages,
    }


def _index_by_id(index: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in index.get("passages", [])}


def validate_citation(index: dict[str, Any], citation: dict[str, Any]) -> dict[str, Any]:
    """Validate exact quote, metadata, transcript-only scope, and management attribution."""
    required = ("id", "quarter", "filename", "page", "speaker", "quote")
    missing = [field for field in required if citation.get(field) in (None, "")]
    if missing:
        raise EvidenceError(f"Citation missing: {', '.join(missing)}")
    source = _index_by_id(index).get(citation["id"])
    if source is None:
        raise EvidenceError("Citation ID is absent from this transcript index")
    for field in ("quarter", "filename", "page", "speaker"):
        if source[field] != citation[field]:
            raise EvidenceError(f"Citation {field} does not match indexed source")
    quote = normalise(citation["quote"])
    if len(quote.split()) < 4 or quote not in normalise(source["text"]):
        raise EvidenceError("Citation quote is not an exact contiguous source passage")
    if not source["management"]:
        raise EvidenceError("Citation is not attributed to a declared management speaker")
    return {field: source[field] for field in ("id", "quarter", "filename", "page", "speaker")} | {"quote": quote}


def validate_commitment_status(index: dict[str, Any], record: dict[str, Any]) -> None:
    """Guard against unsupported outcomes, proxy verdicts, and missing initiating commitments."""
    verdict = record.get("verdict")
    if verdict not in VERDICTS:
        raise EvidenceError("Unsupported commitment verdict")
    origin = record.get("commitment_evidence")
    if not isinstance(origin, dict):
        raise EvidenceError("A commitment verdict needs an initiating commitment citation")
    validate_citation(index, origin)
    if verdict in OUTCOME_VERDICTS:
        outcome = record.get("outcome_evidence")
        if not isinstance(outcome, dict) or not record.get("comparable_outcome"):
            raise EvidenceError("Outcome verdict needs later like-for-like outcome evidence")
        validate_citation(index, outcome)


def _short_quote(text: str, pattern: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", normalise(text))
    for sentence in sentences:
        if re.search(pattern, sentence, flags=re.I) and len(sentence.split()) >= 4:
            return sentence
    return " ".join(normalise(text).split()[:28])


def discover_offline_candidates(index: dict[str, Any]) -> list[dict[str, Any]]:
    """Generate conservative, rule-based leads; never produce verdicts or a trust score."""
    candidates: list[dict[str, Any]] = []
    for passage in index.get("passages", []):
        if not passage.get("management"):
            continue
        for kind, pattern in SIGNALS.items():
            if not re.search(pattern, passage["text"], flags=re.I):
                continue
            quote = _short_quote(passage["text"], pattern)
            citation = {field: passage[field] for field in ("id", "quarter", "filename", "page", "speaker")} | {"quote": quote}
            identifier = hashlib.sha256(f"{passage['id']}|{kind}|{quote}".encode("utf-8")).hexdigest()[:20]
            candidates.append({
                "id": identifier,
                "kind": kind,
                "topic": "Rule-based transcript lead",
                "materiality": "unknown",
                "target_period": "not established",
                "conditions": "Human review required; rule match is not a conclusion.",
                "evidence": citation,
                "evidence_class": "management_statement",
                "independent_corroboration": False,
                "disposition": None,
            })
    return candidates


def coverage_summary(queue: list[dict[str, Any]] | None) -> dict[str, Any]:
    if queue is None:
        return {
            "coverage_status": "unknown_no_candidate_ledger",
            "candidate_count": None,
            "disposition_counts": {},
            "unresolved_by_materiality": {},
            "completeness_claim_allowed": False,
            "release_claim_allowed": False,
        }
    disposition_counts = Counter(
        item["disposition"]["action"] if item.get("disposition") else "unreviewed" for item in queue
    )
    unresolved = Counter(
        item.get("materiality", "unknown") for item in queue if not item.get("disposition")
    )
    blocked = sum(count for level, count in unresolved.items() if level in MATERIALITY_BLOCKERS)
    return {
        "coverage_status": "blocked_unresolved_material_candidates" if blocked else "review_queue_cleared_recall_unknown",
        "candidate_count": len(queue),
        "disposition_counts": dict(sorted(disposition_counts.items())),
        "unresolved_by_materiality": dict(sorted(unresolved.items())),
        "unresolved_material_candidate_count": blocked,
        "completeness_claim_allowed": False,
        "release_claim_allowed": False,
    }


def apply_dispositions(index: dict[str, Any], queue: list[dict[str, Any]], dispositions: dict[str, Any]) -> list[dict[str, Any]]:
    """Apply human decisions after validating all cited candidate evidence again."""
    updated = deepcopy(queue)
    known_ids = {item["id"] for item in updated}
    unknown_ids = set(dispositions) - known_ids
    if unknown_ids:
        raise EvidenceError("Disposition refers to an unknown candidate")
    for item in updated:
        validate_citation(index, item["evidence"])
        decision = dispositions.get(item["id"])
        if decision is None:
            continue
        if not isinstance(decision, dict):
            raise EvidenceError("Disposition must be an object")
        action = decision.get("action")
        if action not in ACTIONS or not normalise(str(decision.get("reason", ""))):
            raise EvidenceError("Disposition needs a valid action and reviewer reason")
        item["disposition"] = {
            "action": action,
            "reason": normalise(str(decision["reason"])),
            "target": normalise(str(decision.get("target", ""))) or None,
            "reviewer": normalise(str(decision.get("reviewer", ""))) or None,
        }
    return updated


def build_workspace(manifest: dict[str, Any]) -> dict[str, Any]:
    index = build_transcript_index(manifest)
    queue = discover_offline_candidates(index)
    for item in queue:
        validate_citation(index, item["evidence"])
    return {"index": index, "queue": queue, "coverage": coverage_summary(queue)}


def build_review_report(index: dict[str, Any], queue: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "company": index["company"],
        "analysis_type": "new-input candidate discovery; human review required",
        "source_scope": index["source_scope"],
        "evidence_policy": {
            "management_statement": "Cited transcript statement from an explicitly mapped management speaker.",
            "management_reported_outcome": "Not independently corroborated by this tool.",
            "analyst_inference": "Not produced automatically.",
            "independent_corroboration": False,
        },
        "overall_trust_assessment": {
            "overall_confidence_score": None,
            "confidence_label": "Not rated",
            "reason": "Candidate discovery and review dispositions do not establish completeness, validated accuracy, or investment suitability.",
        },
        "candidate_queue": queue,
        "coverage": coverage_summary(queue),
        "limitations": [
            "Rule-based candidate discovery is not recall measurement.",
            "Transcript statements are not independent corroboration.",
            "No commitment outcome or trust verdict is inferred automatically.",
        ],
    }


def export_markdown(report: dict[str, Any]) -> str:
    coverage = report.get("coverage", {})
    lines = [
        f"# {report.get('company', 'Trust Analyst')} review export",
        "",
        f"**Analysis type:** {report.get('analysis_type', 'curated demonstration')}",
        "",
        "**Overall trust score:** Not rated",
        "",
        f"**Coverage status:** {coverage.get('coverage_status', 'not supplied')}",
        "",
        "## Limitations",
    ]
    for item in report.get("limitations", ["See evidence policy and human review requirements."]):
        lines.append(f"- {item}")
    lines.extend(["", "## Candidate queue"])
    queue = report.get("candidate_queue", report.get("commitments_tracker", []))
    if not queue:
        lines.append("No candidates or commitments were supplied.")
    for item in queue:
        evidence = item.get("evidence", item.get("commitment_evidence", {}))
        lines.extend([
            f"### {item.get('title', item.get('topic', item.get('id', 'Untitled')))}",
            f"- Status: {item.get('disposition', item.get('verdict', 'human review required'))}",
            f"- Evidence: {evidence.get('quarter', 'unknown')} | {evidence.get('speaker', 'unknown')} | "
            f"{evidence.get('filename', 'unknown')} p.{evidence.get('page', 'unknown')}",
            f"> {evidence.get('quote', 'No citation supplied')}",
            "",
        ])
    return "\n".join(lines)


def load_curated_demo(base_dir: str | Path | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    root = Path(base_dir) if base_dir else Path(__file__).resolve().parents[1]
    report = read_json(root / "sample" / "infosys_v2_curated_demo.json")
    queue_path = root / "sample" / "infosys_v2_demo_queue.json"
    queue = read_json(queue_path).get("queue", []) if queue_path.exists() else []
    report = deepcopy(report)
    report["analysis_type"] = "curated Infosys v2 demonstration; not a template verdict for other companies"
    report.setdefault("coverage", {})["demo_mode"] = "curated verified sample"
    return report, queue
