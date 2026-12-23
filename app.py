"""Streamlit dashboard for curated v2 evidence and human-reviewed discovery work."""

from __future__ import annotations

import json
import os
from pathlib import Path

import streamlit as st

from trust_analyst.core import (
    ACTIONS,
    EvidenceError,
    build_transcript_index,
    export_markdown,
    load_curated_demo,
    read_json,
    write_json,
)
from trust_analyst.providers import (
    DiscoveryScope,
    GeminiProvider,
    OpenAICompatibleProvider,
    make_packet,
    new_provider_run_id,
    save_provider_run,
    validate_model_records,
)


st.set_page_config(page_title="Trust Analyst", page_icon="🔎", layout="wide")
APP_ROOT = Path(__file__).resolve().parent


def _load_workspace(path_text: str):
    workspace = Path(path_text).expanduser()
    index_path = workspace / "transcript_index.json"
    queue_path = workspace / "candidate_queue.json"
    if not index_path.exists() or not queue_path.exists():
        raise EvidenceError("Workspace needs transcript_index.json and candidate_queue.json. Run the CLI index command first.")
    index = read_json(index_path)
    queue_document = read_json(queue_path)
    report_path = workspace / "review_report.json"
    report = read_json(report_path) if report_path.exists() else {
        "company": index["company"],
        "analysis_type": "new-input candidate discovery; human review required",
        "source_scope": index["source_scope"],
        "candidate_queue": queue_document["queue"],
        "coverage": queue_document.get("coverage", {}),
        "overall_trust_assessment": {"overall_confidence_score": None, "confidence_label": "Not rated"},
        "limitations": ["Run CLI review after adding human dispositions to create an exportable review report."],
    }
    return workspace, index, queue_document["queue"], report


def _load_curated_q2fy27_benchmark() -> dict:
    """Build a local index for only the documented one-page benchmark packet."""
    manifest = read_json(APP_ROOT / "sample" / "q2fy27_benchmark_manifest.json")
    for transcript in manifest["transcripts"]:
        transcript["path"] = str(APP_ROOT / transcript["path"])
    return build_transcript_index(manifest, selected_pages={"Q2FY27": {4}})


def _citation(item: dict):
    evidence = item.get("evidence", item.get("commitment_evidence", {}))
    st.caption(f"{evidence.get('quarter', 'Unknown quarter')} | {evidence.get('speaker', 'Unknown speaker')} | "
               f"{evidence.get('filename', 'Unknown file')} p.{evidence.get('page', 'Unknown page')}")
    st.code(evidence.get("quote", "No exact quote supplied"), language=None)


def _show_commitments(report: dict):
    rows = report.get("commitments_tracker", [])
    if not rows:
        st.info("New inputs do not receive prebuilt commitment verdicts. Review candidates first.")
        return
    st.dataframe([
        {"ID": row["id"], "Category": row["category"], "Verdict": row["verdict"],
         "Period": row["target_period"], "Materiality": row["materiality"]}
        for row in rows
    ], use_container_width=True, hide_index=True)
    for row in rows:
        with st.expander(f"{row['id']} - {row['commitment_made']}"):
            st.write(row["analyst_note"])
            _citation({"commitment_evidence": row["commitment_evidence"]})
            for evidence in row.get("evidence_trail", []):
                _citation({"evidence": evidence})


def _show_investigations(report: dict):
    investigations = report.get("investigations", [])
    if not investigations:
        st.info("No human-reviewed investigations exist for this workspace yet.")
        return
    for finding in investigations:
        with st.expander(finding["topic"]):
            st.write(finding["answer"])
            st.caption(f"Interpretation: {finding.get('interpretation_classification', 'not labeled')}")
            for evidence in finding.get("evidence", []):
                _citation({"evidence": evidence})


def _show_queue(queue: list[dict], workspace: Path | None):
    if not queue:
        st.info("No candidate queue is available for this view.")
        return
    st.dataframe([
        {"ID": item.get("id"), "Kind": item.get("kind"), "Topic": item.get("topic"),
         "Materiality": item.get("materiality"),
         "Disposition": (item.get("disposition") or {}).get("action", "unreviewed")}
        for item in queue
    ], use_container_width=True, hide_index=True)
    selected = st.selectbox("Inspect candidate", [item["id"] for item in queue])
    candidate = next(item for item in queue if item["id"] == selected)
    _citation(candidate)
    st.caption("A candidate is a lead, not a verdict. Its citation must survive human review.")
    if workspace:
        with st.form("disposition"):
            action = st.selectbox("Human action", sorted(ACTIONS))
            reason = st.text_area("Reviewer reason")
            reviewer = st.text_input("Reviewer (optional)")
            submitted = st.form_submit_button("Save disposition draft")
        if submitted:
            if not reason.strip():
                st.error("A reviewer reason is required.")
            else:
                disposition_path = workspace / "dispositions.json"
                existing = read_json(disposition_path) if disposition_path.exists() else {}
                existing[selected] = {"action": action, "reason": reason.strip(), "reviewer": reviewer.strip() or None}
                write_json(disposition_path, existing)
                st.success("Saved dispositions.json. Run the CLI review command to validate and compile it.")


def _float_or_none(value: str) -> float | None:
    return float(value) if value.strip() else None


def _adapter(provider_name: str):
    return OpenAICompatibleProvider() if provider_name == "OpenAI-compatible (Luna)" else GeminiProvider()


def _stage_provider_submission() -> None:
    """Copy a one-time key before the rerun, then clear widget-backed values legally."""
    st.session_state["provider_pending_submission"] = {
        "api_key": st.session_state.get("provider_private_key", ""),
        "credential_mode": st.session_state.get("provider_credential_mode", "Private one-time entry"),
    }
    # Streamlit permits widget-state changes in an on_click callback, before rerendering.
    st.session_state["provider_private_key"] = ""
    st.session_state["provider_consent"] = False


def _show_last_provider_result() -> None:
    result = st.session_state.get("provider_result")
    if not result:
        return
    st.success(f"Run saved to {result['run_dir']}")
    st.caption("The model output below is not a finding. Each accepted candidate remains unreviewed.")
    st.code(result["raw_text"] or "<empty response>", language="json")
    st.json({"usage": result["usage"], "checks": result["checks"], "rejections": result["rejections"]})
    for candidate in result["accepted"]:
        with st.expander(f"Accepted unreviewed lead: {candidate['topic']}"):
            st.write(candidate["metric_and_basis"])
            _citation(candidate)


def _provider_tab(index: dict | None, default_artifact_root: Path) -> None:
    st.subheader("Optional bounded AI review")
    st.caption("Disabled by default. This sends only the passages you select below, exactly once, after consent.")
    if index is None:
        st.info("For the curated demo, enable the local Q2 FY27 benchmark packet below. New transcript workspaces are ready immediately.")
        if st.checkbox("Prepare the local Q2 FY27 page 4 benchmark", key="prepare_q2_benchmark"):
            try:
                index = _load_curated_q2fy27_benchmark()
                st.caption("Prepared locally from data/Q2FY27-3.pdf; no transcript text has been sent.")
            except (EvidenceError, OSError) as exc:
                st.error(f"Could not prepare benchmark: {exc}")
                return
        else:
            return

    management = [row for row in index.get("passages", []) if row.get("management")]
    if not management:
        st.error("This index has no declared management passages. Add explicit speaker mapping before provider review.")
        return
    page_options = sorted({(row["quarter"], row["filename"], row["page"]) for row in management})
    chosen_page = st.selectbox(
        "Transcript page to send", page_options,
        format_func=lambda item: f"{item[0]} | {item[1]} p.{item[2]}",
    )
    page_rows = [row for row in management if (row["quarter"], row["filename"], row["page"]) == chosen_page]
    source_ids = [row["id"] for row in page_rows]
    selected_ids = st.multiselect(
        "Management passages included in the one packet (maximum four)", source_ids,
        default=source_ids[:4], max_selections=4,
        help="Read each passage below before consenting. Nothing outside this selection is sent.",
    )
    for row in page_rows:
        if row["id"] in selected_ids:
            with st.expander(f"Selected: {row['id']} — {row['speaker']}", expanded=True):
                st.write(row["text"])

    st.markdown("#### Provider settings")
    provider_name = st.selectbox("Provider", ("OpenAI-compatible (Luna)", "Gemini"))
    model = st.text_input("Model ID", placeholder="Enter the model ID enabled for your account")
    base_url = None
    if provider_name == "OpenAI-compatible (Luna)":
        base_url = st.text_input(
            "OpenAI-compatible base URL", value="https://api.openai.com/v1",
            help="Editable endpoint. A model/key does not prove this endpoint or model is available.",
        )
        st.caption("The prior local prototype used `gpt-6-luna`; enter it only if your provider/account documentation confirms it.")
    else:
        st.caption("Gemini model availability and pricing vary by account. Enter a model ID confirmed for your account.")

    left, middle, right = st.columns(3)
    with left:
        input_rate = st.text_input("Input USD per 1M tokens (optional)", key="provider_input_rate")
    with middle:
        output_rate = st.text_input("Output USD per 1M tokens (optional)", key="provider_output_rate")
    with right:
        estimate_guard = st.text_input("Personal estimate guard USD (optional)", value="0.25")
    artifact_root_text = st.text_input("Run artifact folder", str(default_artifact_root))

    try:
        selected_rows, packet = make_packet(index, tuple(selected_ids))
        scope = DiscoveryScope(
            provider="openai" if provider_name.startswith("OpenAI") else "gemini",
            model=model,
            source_ids=tuple(selected_ids),
            base_url=base_url.strip() if base_url else None,
            input_usd_per_million_tokens=_float_or_none(input_rate),
            output_usd_per_million_tokens=_float_or_none(output_rate),
            estimate_guard_usd=_float_or_none(estimate_guard),
        )
        scope.validate(packet)
        estimate = scope.cost_estimate(packet)
        st.json({
            "packet_bytes": len(packet.encode("utf-8")), "max_packet_bytes": scope.max_packet_bytes,
            "max_output_tokens": scope.max_output_tokens, "timeout_seconds": scope.timeout_seconds,
            "request_count": 1, "retries": 0, "cost_estimate": estimate,
        })
    except (ValueError, EvidenceError) as exc:
        st.warning(f"Configure a valid bounded request before consent: {exc}")
        return

    if estimate["available"] and not estimate["within_estimate_guard"]:
        st.error("The conservative estimate exceeds your personal estimate guard. Adjust the scope, rates, or guard before requesting.")
        return
    st.caption("Any displayed cost is a local estimate from your rates, not a provider-enforced bill cap or invoice.")
    credential_mode = st.radio(
        "Credential source", ("Private one-time entry", "Process environment"), horizontal=True,
        key="provider_credential_mode",
    )
    st.text_input(
        "Private API key (cleared after submit; never written)", type="password", key="provider_private_key",
        disabled=credential_mode != "Private one-time entry",
    )
    environment_name = "OPENAI_API_KEY" if provider_name.startswith("OpenAI") else "GEMINI_API_KEY"
    if credential_mode == "Process environment":
        st.caption(f"The app will read `{environment_name}` only after you submit this form. It never loads a .env file.")
    consent = st.checkbox(
        "I reviewed the selected page/passages and consent to one external provider request using this packet.",
        key="provider_consent",
    )
    st.button(
        "Send one bounded request", type="primary", disabled=not consent,
        on_click=_stage_provider_submission,
    )
    pending_submission = st.session_state.pop("provider_pending_submission", None)
    if not pending_submission:
        _show_last_provider_result()
        return

    api_key = (
        str(pending_submission["api_key"]).strip()
        if pending_submission["credential_mode"] == "Private one-time entry"
        else os.environ.get(environment_name, "")
    )
    if not api_key:
        st.error("No private credential was available for this requested call. No provider request was made.")
        return
    run_id = new_provider_run_id()
    try:
        with st.spinner("Sending one bounded request; the app will not retry it."):
            response = _adapter(provider_name).discover(scope, packet, api_key)
        accepted, rejected, checks = validate_model_records(index, scope, response.raw_text, run_id)
        run_dir = save_provider_run(
            artifact_root_text, index, scope, selected_rows, packet, response, accepted, rejected, checks, run_id=run_id,
        )
        st.session_state["provider_result"] = {
            "run_dir": str(run_dir), "raw_text": response.raw_text, "usage": response.usage,
            "accepted": accepted, "rejections": rejected, "checks": checks,
        }
    except Exception as exc:  # The error is shown, but no retry is attempted.
        run_dir = save_provider_run(
            artifact_root_text, index, scope, selected_rows, packet, None, [], [], [], error=exc, run_id=run_id,
        )
        st.error(f"One request failed or was rejected: {type(exc).__name__}. Details were saved to {run_dir}.")
        return
    _show_last_provider_result()


def main() -> None:
    st.title("Trust Analyst")
    st.caption("Evidence-led management-statement review. Not financial advice, not a completeness claim, and not an autonomous trust score.")
    mode = st.sidebar.radio("Data source", ("Curated Infosys v2 demo", "New transcript workspace"))
    workspace: Path | None = None
    provider_index: dict | None = None
    provider_artifact_root = Path("workspace") / "provider_runs"
    if mode == "Curated Infosys v2 demo":
        report, queue = load_curated_demo()
        report["candidate_queue"] = queue
        st.sidebar.info("Curated sample: verified for this demonstration only. It is not a template verdict for new companies.")
    else:
        workspace_text = st.sidebar.text_input("Workspace path", "workspace")
        try:
            workspace, provider_index, queue, report = _load_workspace(workspace_text)
            provider_artifact_root = workspace / "provider_runs"
            st.sidebar.success("Loaded local workspace")
        except (EvidenceError, OSError, json.JSONDecodeError) as exc:
            st.error(str(exc))
            st.stop()

    coverage = report.get("coverage", {})
    left, middle, right = st.columns(3)
    left.metric("Trust score", "Not rated")
    middle.metric("Coverage", coverage.get("coverage_status", "unknown"))
    right.metric("Candidates", coverage.get("candidate_count", len(queue)))
    st.warning("Transcript citations show management statements or management-reported outcomes. They are not independent corroboration.")
    tabs = st.tabs(("Commitments", "Revisions & investigations", "Candidate queue", "Evidence & coverage", "Optional AI review", "Export"))
    with tabs[0]:
        _show_commitments(report)
    with tabs[1]:
        _show_investigations(report)
    with tabs[2]:
        _show_queue(queue, workspace)
    with tabs[3]:
        st.json(coverage)
        st.markdown("New inputs remain candidate discoveries until a reviewer validates citations and records dispositions.")
    with tabs[4]:
        _provider_tab(provider_index, provider_artifact_root)
    with tabs[5]:
        exportable = dict(report)
        exportable["candidate_queue"] = queue
        st.download_button("Download JSON", json.dumps(exportable, ensure_ascii=False, indent=2), "trust_analyst_report.json")
        st.download_button("Download Markdown", export_markdown(exportable), "trust_analyst_report.md")


if __name__ == "__main__":
    main()
