import os
import re
import json
import pymupdf 

DOC_TYPE_MAP = {
    "1": "IFRS_USD_Press_Release",
    "2": "Fact_Sheet",
    "3": "Earnings_Call_Transcript"
}

def parse_filename(filename: str):
    """Extracts (fiscal_year, quarter, doc_type_code) for true chronological sorting."""
    match = re.match(r"Q([1-4])FY(\d{2})-([1-3])\.pdf$", filename, re.IGNORECASE)
    if not match:
        return None
    quarter = int(match.group(1))
    fy = int(match.group(2))
    doc_code = match.group(3)
    return (fy, quarter, doc_code)

def extract_all_documents(data_dir: str = "data") -> dict:
    files = []
    for fname in os.listdir(data_dir):
        parsed = parse_filename(fname)
        if parsed:
            files.append((parsed, fname))

    # Sort chronologically: FY25 Q3 -> FY25 Q4 -> FY26 Q1 ... -> FY27 Q2
    files.sort(key=lambda x: (x[0][0], x[0][1], x[0][2]))

    quarters_data = {}
    for (fy, quarter, doc_code), fname in files:
        q_label = f"Q{quarter}FY{fy}"
        doc_type = DOC_TYPE_MAP[doc_code]
        filepath = os.path.join(data_dir, fname)

        doc = pymupdf.open(filepath)
        pages_text = [page.get_text("text") for page in doc]
        full_text = "\n".join(pages_text).strip()

        if q_label not in quarters_data:
            quarters_data[q_label] = {}

        quarters_data[q_label][doc_type] = {
            "filename": fname,
            "char_count": len(full_text),
            "text": full_text
        }
        print(f"Parsed {fname} -> {q_label} [{doc_type}] ({len(full_text):,} chars)")

    return quarters_data

if __name__ == "__main__":
    os.makedirs("output", exist_ok=True)
    extracted = extract_all_documents("data")
    with open("output/parsed_corpus.json", "w", encoding="utf-8") as f:
        json.dump(extracted, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {len(extracted)} quarters to output/parsed_corpus.json")