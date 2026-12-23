# Release-candidate acceptance checklist

Run these checks locally before committing or publishing.

## Clean clone and offline dashboard

```cmd
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m streamlit run app.py
```

- The curated Infosys v2 view loads without a key or network call.
- It shows `Not rated`, source evidence, candidate queue, and a non-complete coverage status.
- It labels the demo as curated rather than applying it to arbitrary inputs.

## CLI demo and new input workspace

```cmd
trust-analyst demo --out workspace\demo_export
trust-analyst index --manifest my_manifest.json --workspace workspace\company
```

- The demo writes JSON and Markdown.
- New indexing requires an existing PDF, a quarter, and management-speaker mapping.
- New input output contains review candidates only, no overall rating or automatic commitment verdict.

## Citation and review gates

```cmd
.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

- A valid management quote is accepted.
- A wrong quote, page/speaker mismatch, or analyst question is rejected.
- A disposition without a reason is rejected.
- No candidate ledger and unresolved material candidates both keep completeness/release claims blocked.

## Optional API smoke, user controlled

Do not run this for the release check. If you later add an approved provider adapter, verify it receives only explicit pages/source IDs, sends one bounded no-retry request, records usage/cost, validates each citation locally, and leaves candidates unreviewed until a human disposition exists.
