from pydantic import BaseModel, Field
from typing import List, Literal

class QuarterExtraction(BaseModel):
    quarter: str = Field(description="e.g., Q3FY25")
    commitments: List[str] = Field(
        description="Verbatim or near-verbatim forward-looking commitments, guidance bands, margin targets, hiring plans, AI milestones, or capital allocation pledges made by management in this quarter."
    )
    reported_actuals: List[str] = Field(
        description="Key actual financial and operational metrics reported in this quarter (CC revenue growth %, EBIT margin %, large deal TCV, FCF conversion, headcount/attrition, AI revenue %)."
    )

class CommitmentEvaluation(BaseModel):
    id: str = Field(description="Unique ID like COMM-01, COMM-02")
    category: Literal[
        "Revenue Guidance",
        "Operating Margin",
        "Capital Allocation",
        "AI & Strategic Execution",
        "Hiring & Operations",
        "Leadership & Governance"
    ]
    commitment_made: str = Field(description="Specific promise or target stated by management.")
    quarter_announced: str = Field(description="Quarter when the commitment was made, e.g., Q4FY25.")
    source_document: str = Field(description="Exact filename(s) where the commitment was made, e.g., Q4FY25-1.pdf, Q4FY25-3.pdf.")
    what_actually_happened: str = Field(description="Factual outcome based on subsequent quarters' filings.")
    verdict: Literal[
        "Delivered",
        "Delivered / Raised",
        "Delayed",
        "Revised Downward",
        "Failed",
        "In Progress"
    ]
    evidence_quote: str = Field(description="Direct supporting quote or exact metric from the subsequent filing.")
    evidence_source: str = Field(description="Exact filename(s) proving the outcome, e.g., Q4FY26-1.pdf.")
    analyst_note: str = Field(description="Brief explanation of why management met, missed, or altered this commitment (e.g., macro headwinds vs. execution).")

class TrustAssessment(BaseModel):
    overall_confidence_score: float = Field(description="Score from 1.0 to 10.0 reflecting management trustworthiness.")
    confidence_label: Literal["High", "Moderate-High", "Moderate", "Low"]
    executive_summary: str = Field(description="Concise 3-4 sentence verdict for an institutional investor.")
    where_management_delivered: List[str]
    where_management_delayed_or_revised: List[str]
    forward_looking_guidance_for_investors: List[str] = Field(
        description="Actionable rules of thumb on how much weight to give future Infosys guidance."
    )

class InfosysTrustReport(BaseModel):
    company: str = "Infosys Limited"
    analysis_period: str = "Q3 FY25 to Q2 FY27 (Last Two Years)"
    overall_trust_assessment: TrustAssessment
    commitments_tracker: List[CommitmentEvaluation]