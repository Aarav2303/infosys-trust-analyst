import tempfile
import unittest
from pathlib import Path

import pymupdf

from trust_analyst.core import (
    EvidenceError,
    _speaker_segments,
    apply_dispositions,
    build_transcript_index,
    build_review_report,
    coverage_summary,
    discover_offline_candidates,
    validate_commitment_status,
    validate_citation,
)
from trust_analyst.providers import (
    CANDIDATE_RESPONSE_SCHEMA,
    OPENAI_RESPONSE_FORMAT,
    DiscoveryScope,
    MockProvider,
    make_packet,
    validate_model_records,
)

from .fixtures import CITATION, INDEX


class TrustAnalystCoreTests(unittest.TestCase):
    def test_valid_management_citation(self):
        self.assertEqual(validate_citation(INDEX, CITATION)["speaker"], "Example Chief Executive")

    def test_invalid_quote_and_analyst_question_are_rejected(self):
        with self.assertRaises(EvidenceError):
            validate_citation(INDEX, CITATION | {"quote": "This was never said."})
        analyst = CITATION | {"id": "Q1FY27:3:1", "page": 3, "speaker": "Analyst Person"}
        with self.assertRaises(EvidenceError):
            validate_citation(INDEX, analyst)

    def test_colonless_management_header_carries_to_next_pdf_page(self):
        """Q2 FY27 transcript p.3 labels Jayesh; p.4 continues without a header."""
        speakers = {"Jayesh Sanghrajka"}
        page_three, carried = _speaker_segments(
            "Jayesh Sanghrajka\nThank you, Salil. Let me begin with broader environment.", speakers
        )
        page_four, after_page_four = _speaker_segments(
            "Revenue growth was below our expectations, while AI first revenue now accounts for 10.5% of our revenues.",
            speakers,
            carried,
        )
        self.assertEqual(page_three[0][0], "Jayesh Sanghrajka")
        self.assertTrue(page_three[0][2])
        self.assertEqual(page_four[0][0], "Jayesh Sanghrajka")
        self.assertTrue(page_four[0][2])
        self.assertEqual(after_page_four, "Jayesh Sanghrajka")

    def test_colonless_analyst_header_never_becomes_management_on_continuation(self):
        speakers = {"Jayesh Sanghrajka"}
        _page, carried = _speaker_segments("Analyst Person\nCould you comment on pricing?", speakers)
        continuation, _after = _speaker_segments("Please also explain the guidance change.", speakers, carried)
        self.assertEqual(continuation[0][0], "Analyst Person")
        self.assertFalse(continuation[0][2])

    def test_selected_page_index_scans_prior_page_for_management_continuation(self):
        """Selected Q2 FY27-like p.4 is retained even though the label is on p.3."""
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "continuation.pdf"
            document = pymupdf.open()
            first_page = document.new_page()
            first_page.insert_text((72, 72), "Jayesh Sanghrajka\nThank you, Salil. Let me begin.")
            second_page = document.new_page()
            second_page.insert_text((72, 72), "Revenue growth was below our expectations.")
            document.save(pdf_path)
            document.close()
            index = build_transcript_index({
                "company": "Example Company",
                "transcripts": [{
                    "quarter": "Q2FY27",
                    "path": str(pdf_path),
                    "management_speakers": ["Jayesh Sanghrajka"],
                }],
            }, selected_pages={"Q2FY27": {2}})
        self.assertEqual(len(index["passages"]), 1)
        self.assertEqual(index["passages"][0]["page"], 2)
        self.assertEqual(index["passages"][0]["speaker"], "Jayesh Sanghrajka")
        self.assertTrue(index["passages"][0]["management"])

    def test_unknown_coverage_cannot_claim_completeness(self):
        state = coverage_summary(None)
        self.assertEqual(state["coverage_status"], "unknown_no_candidate_ledger")
        self.assertFalse(state["completeness_claim_allowed"])

    def test_unreviewed_candidates_block_release_and_dispositions_require_reason(self):
        candidate = {
            "id": "candidate-1",
            "materiality": "unknown",
            "evidence": CITATION,
            "disposition": None,
        }
        self.assertEqual(coverage_summary([candidate])["coverage_status"], "blocked_unresolved_material_candidates")
        with self.assertRaises(EvidenceError):
            apply_dispositions(INDEX, [candidate], {"candidate-1": {"action": "tracked"}})

    def test_new_inputs_are_candidates_not_scores_or_verdicts(self):
        queue = discover_offline_candidates(INDEX)
        report = build_review_report(INDEX, queue)
        self.assertIsNone(report["overall_trust_assessment"]["overall_confidence_score"])
        self.assertIn("candidate discovery", report["analysis_type"])

    def test_mock_provider_enforces_explicit_one_request_scope(self):
        scope = DiscoveryScope("mock", "fixture", ("Q1FY27:2:1",))
        self.assertEqual(MockProvider().discover(scope, "small packet").raw_text, '{"records": []}')
        with self.assertRaises(ValueError):
            DiscoveryScope("mock", "fixture", (), max_requests=1).validate("packet")

    def test_openai_strict_schema_matches_local_candidate_contract(self):
        self.assertEqual(OPENAI_RESPONSE_FORMAT["type"], "json_schema")
        self.assertTrue(OPENAI_RESPONSE_FORMAT["json_schema"]["strict"])
        record_schema = CANDIDATE_RESPONSE_SCHEMA["properties"]["records"]["items"]
        self.assertFalse(record_schema["additionalProperties"])
        self.assertEqual(set(record_schema["required"]), {
            "source_id", "quarter", "filename", "page", "speaker", "exact_quote", "kind", "topic",
            "metric_and_basis", "materiality", "target_period", "conditions",
        })
        self.assertEqual(CANDIDATE_RESPONSE_SCHEMA["properties"]["records"]["maxItems"], 2)

    def test_mock_provider_candidate_needs_exact_source_metadata_and_quote(self):
        source_ids = ("Q1FY27:2:1",)
        _rows, packet = make_packet(INDEX, source_ids)
        scope = DiscoveryScope("mock", "fixture", source_ids)
        response = MockProvider([{
            "source_id": "Q1FY27:2:1",
            "quarter": "Q1FY27",
            "filename": "example-call.pdf",
            "page": 2,
            "speaker": "Example Chief Executive",
            "exact_quote": CITATION["quote"],
            "kind": "projection",
            "topic": "Revenue outlook",
            "metric_and_basis": "Management expectation for next financial year.",
            "materiality": "unknown",
            "target_period": "next financial year",
            "conditions": "Subject to client budgets.",
        }]).discover(scope, packet)
        accepted, rejected, checks = validate_model_records(INDEX, scope, response.raw_text, "fixture-run")
        self.assertEqual(len(accepted), 1)
        self.assertEqual(accepted[0]["candidate_origin"], "provider_discovery_unreviewed")
        self.assertFalse(rejected)
        self.assertTrue(checks[0]["valid"])

    def test_mock_provider_rejects_fabricated_or_mismatched_citation(self):
        source_ids = ("Q1FY27:2:1",)
        _rows, packet = make_packet(INDEX, source_ids)
        scope = DiscoveryScope("mock", "fixture", source_ids)
        response = MockProvider([{
            "source_id": "Q1FY27:2:1",
            "quarter": "Q1FY27",
            "filename": "example-call.pdf",
            "page": 99,
            "speaker": "Example Chief Executive",
            "exact_quote": CITATION["quote"],
            "kind": "projection",
            "topic": "Bad page",
            "metric_and_basis": "Test only.",
            "materiality": "unknown",
            "target_period": "next financial year",
            "conditions": "Test only.",
        }]).discover(scope, packet)
        accepted, rejected, checks = validate_model_records(INDEX, scope, response.raw_text, "fixture-run")
        self.assertFalse(accepted)
        self.assertEqual(len(rejected), 1)
        self.assertFalse(checks[0]["valid"])

    def test_unsupported_or_proxy_commitment_status_is_rejected(self):
        with self.assertRaises(EvidenceError):
            validate_commitment_status(INDEX, {"verdict": "Moderate", "commitment_evidence": CITATION})
        with self.assertRaises(EvidenceError):
            validate_commitment_status(INDEX, {
                "verdict": "Delivered", "commitment_evidence": CITATION, "comparable_outcome": False
            })


if __name__ == "__main__":
    unittest.main()
