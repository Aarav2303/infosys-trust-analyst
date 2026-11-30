import os
import json
from dotenv import load_dotenv
from openai import OpenAI
from schemas import QuarterExtraction, InfosysTrustReport

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")

def call_llm_structured(system_prompt: str, user_prompt: str, response_schema, effort: str = "medium"):
    completion = client.beta.chat.completions.parse(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format=response_schema,
        reasoning_effort=effort,
    )
    return completion.choices[0].message.parsed

def run_pipeline():
    with open("output/parsed_corpus.json", "r", encoding="utf-8") as f:
        corpus = json.load(f)

    # PASS 1: Load cached extractions if available, otherwise extract quarter by quarter
    if os.path.exists("output/pass1_extractions.json"):
        print("[Pass 1] Loading cached extractions from output/pass1_extractions.json...")
        with open("output/pass1_extractions.json", "r", encoding="utf-8") as f:
            quarterly_summaries = json.load(f)
    else:
        quarterly_summaries = []
        pass1_system = (
            "You are an institutional equity research analyst auditing Infosys management. "
            "Extract ONLY factual, verifiable forward-looking commitments (revenue guidance, margin bands, "
            "hiring plans, AI/Topaz targets, capital return policies, deal ramp-up expectations, and governance/succession updates) "
            "and exact reported actuals from the provided documents. Include exact numbers and document filenames."
        )

        for quarter, docs in corpus.items():
            print(f"[Pass 1] Extracting signals for {quarter} using {MODEL}...")
            combined_text = ""
            for doc_type, info in docs.items():
                combined_text += f"\n--- FILE: {info['filename']} ({doc_type}) ---\n{info['text']}\n"

            extraction = call_llm_structured(
                system_prompt=pass1_system,
                user_prompt=f"Quarter: {quarter}\n\nDocuments:\n{combined_text}",
                response_schema=QuarterExtraction,
                effort="low",
            )
            quarterly_summaries.append(extraction.model_dump())

        with open("output/pass1_extractions.json", "w", encoding="utf-8") as f:
            json.dump(quarterly_summaries, f, indent=2, ensure_ascii=False)

    # PASS 2: Cross-reference commitments against later actuals & score trustworthiness
    print(f"\n[Pass 2] Evaluating commitment outcomes and generating final JSON report...")
    pass2_system = (
        "You are a senior portfolio manager evaluating whether Infosys management is trustworthy "
        "based strictly on the chronological quarter-by-quarter evidence provided (Q3 FY25 to Q2 FY27). "
        "Compare every major commitment made in earlier quarters against actual reported outcomes in later quarters. "
        "Identify 10 to 12 distinct commitments spanning Revenue Guidance, Operating Margin, "
        "Capital Allocation (including buybacks and interim dividends), AI & Strategic Execution, "
        "Hiring & Operations, and Leadership & Governance (including CEO succession planning and board governance). "
        "CRITICAL: Every 'evidence_quote' MUST be a direct verbatim quote or exact reported metric line "
        "from the filings—never write third-person summaries like 'Management said...' inside evidence_quote. "
        "Every conclusion MUST cite exact source filenames."
    )

    final_report = call_llm_structured(
        system_prompt=pass2_system,
        user_prompt=f"Chronological Quarterly Data (Q3 FY25 to Q2 FY27):\n{json.dumps(quarterly_summaries, indent=2)}",
        response_schema=InfosysTrustReport,
        effort="high",  # Deep reasoning for final cross-quarter synthesis
    )

    output_path = "output/infosys_trust_analysis.json"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(final_report.model_dump_json(indent=2))

    print(f"\nDone! Final investor JSON saved to {output_path}")

if __name__ == "__main__":
    run_pipeline()