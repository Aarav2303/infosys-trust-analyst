# Infosys Management Trustworthiness Audit (Q3 FY25 – Q2 FY27)

An automated, two-pass Python and LLM research pipeline that audits **Infosys Limited's** management credibility over an eight-quarter window (**Q3 FY25 to Q2 FY27**). The pipeline parses 24 official quarterly disclosures, extracts forward-looking commitments, cross-references them against subsequent reported actuals, and generates a strictly typed, citation-backed JSON report (`output/infosys_trust_analysis.json`).

---

## Executive Verdict

* **Overall Confidence Score:** `6.5 / 10` (**Moderate**)
* **Primary Deliverable:** [`output/infosys_trust_analysis.json`](output/infosys_trust_analysis.json)

### Summary of Findings
Infosys demonstrates a mixed but generally credible execution record across the eight quarters audited:
* **Where Management Delivered:** FY26 revenue growth finished at **3.1% constant currency (CC)**, landing within the upgraded `3.0%–3.5%` guidance band (`Q3FY26-1.pdf`, `Q4FY26-1.pdf`). Reported operating margin (**20.3%** IFRS; **21.0%** adjusted) met the `20%–22%` target band, FY26 free-cash-flow conversion reached **112.6%** of net profit (exceeding the `>100%` commitment), the **₹18,000 crore** share buyback was completed on schedule, and FY26 fresher onboarding exceeded **20,000** hires (`Q4FY26-1.pdf`, `Q4FY26-3.pdf`).
* **Where Management Delayed or Revised:** FY25 CC revenue growth of **4.2%** missed the Q3 FY25 guidance floor of `4.5%–5.0%` (`Q3FY25-1.pdf`, `Q4FY25-1.pdf`). In FY27, initial CC growth guidance of `1.5%–3.5%` was revised downward twice—first to `1.5%–3.0%` in Q1 FY27 and then to `1%–2%` in Q2 FY27 (`Q4FY26-1.pdf`, `Q1FY27-1.pdf`, `Q2FY27-1.pdf`). Additionally, while AI project counts scaled past 4,600, disclosures do not provide a like-for-like deployment count for the 100+ client-deployable GenAI agents promised in Q3 FY25 (`Q3FY25-3.pdf`, `Q3FY26-3.pdf`).

| ID | Category | Commitment / Guidance | Quarter | Verdict | Key Evidence & Source |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **COMM-01** | Revenue Guidance | FY25 CC growth revised to `4.5%–5.0%` | Q3 FY25 | **Failed** | Delivered `4.2%` CC (`$19,277M`) (`Q4FY25-1.pdf`) |
| **COMM-02** | Revenue Guidance | FY26 CC growth set at `0%–3%`, raised to `3.0%–3.5%` | Q4 FY25 | **Delivered / Raised** | Delivered `3.1%` CC (`$20,158M`) (`Q4FY26-1.pdf`) |
| **COMM-03** | Revenue Guidance | FY27 CC growth set at `1.5%–3.5%` | Q4 FY26 | **Revised Downward** | Cut to `1.5%–3.0%` (Q1) and `1%–2%` (Q2); H1 at `1.9%` CC (`Q2FY27-1.pdf`) |
| **COMM-04** | Operating Margin | FY26 EBIT margin band `20%–22%` | Q4 FY25 | **Delivered** | `20.3%` IFRS / `21.0%` adjusted (`Q4FY26-1.pdf`, `Q4FY26-2.pdf`) |
| **COMM-05** | Operating Margin | FY27 EBIT margin band `20%–22%` | Q4 FY26 | **In Progress** | H1 FY27 operating margin at `21.0%` (`Q2FY27-1.pdf`) |
| **COMM-06** | Capital Allocation | FY26 FCF conversion `>100%` of net profit | Q4 FY25 | **Delivered** | `$3,733M` FCF; `112.6%` reported / `106%` adjusted (`Q4FY26-1.pdf`) |
| **COMM-07** | Capital Allocation | `₹18,000 Cr` tender buyback at `₹1,800/share` | Q2 FY26 | **Delivered** | Completed in Q3 FY26 (`Q3FY26-1.pdf`, `Q4FY26-1.pdf`) |
| **COMM-08** | Capital Allocation | `₹23/share` FY26 interim dividend (+9.5% YoY) | Q2 FY26 | **Delivered / Raised** | FY26 total dividend `₹48/share`; Q2 FY27 interim `₹26/share` (`Q4FY26-3.pdf`, `Q2FY27-1.pdf`) |
| **COMM-09** | Hiring & Operations | Onboard `20,000+` freshers in FY26 | Q4 FY25 | **Delivered** | `20,000+` freshers onboarded (`Q4FY26-3.pdf`) |
| **COMM-10** | Hiring & Operations | Recruit `~20,000` graduates in FY27 | Q1 FY27 | **In Progress** | `~13,000` hired in H1 FY27 (`Q2FY27-3.pdf`) |
| **COMM-11** | AI Execution | Develop `100+` GenAI agents for client deployment | Q3 FY25 | **In Progress** | `500+` agents built & `10.5%` AI revenue share by Q2 FY27 (`Q3FY26-3.pdf`, `Q2FY27-1.pdf`) |
| **COMM-12** | Governance | Board dividend approvals & CEO succession visibility | Q4 FY25 | **In Progress** | Formal dividend approvals verified; no explicit CEO succession timeline in filings (`Q4FY26-3.pdf`) |

---

## Corpus & Data Sourcing

All 24 source PDFs in `data/` are primary Infosys investor disclosures spanning **Q3 FY25 through Q2 FY27**, following a standardized naming convention (`Q<Quarter>FY<Year>-<DocType>.pdf`):
* **`-1.pdf` — IFRS USD Press Release:** Audited/unaudited financial statements, headline revenue growth, operating margins, and official guidance bands.
* **`-2.pdf` — Fact Sheet:** Granular segment performance, client metrics, utilization, attrition, and cash flow breakdowns.
* **`-3.pdf` — Earnings Call Transcript:** Management commentary and analyst Q&A detailing operational targets, AI adoption, hiring plans, and capital allocation context.

---

## Pipeline Architecture

```text
data/ (24 PDFs: Q3FY25–Q2FY27)
  │
  ▼
src/parser.py       ──► Extracts & chronologically sorts ~690k chars via PyMuPDF
  │
  ▼
src/analyzer.py     ──► Pass 1: Extracts quarterly commitments & actuals (gpt-6-luna)
                    ──► Pass 2: Cross-references outcomes & enforces Pydantic schemas (src/schemas.py)
  │
  ▼
output/infosys_trust_analysis.json

## Repository Structure

infosys-trust-analyst/
├── data/                          # 24 official Infosys quarterly PDFs (Q3FY25 to Q2FY27)
├── src/
│   ├── schemas.py                 # Pydantic models enforcing structured JSON output
│   ├── parser.py                  # Chronological PDF parser (PyMuPDF)
│   └── analyzer.py                # Two-pass LLM extraction & verification pipeline
├── output/
│   ├── pass1_extractions.json     # Cached quarter-by-quarter factual extractions
│   └── infosys_trust_analysis.json# Final institutional-grade audit JSON
├── .gitignore
├── requirements.txt
└── README.md
