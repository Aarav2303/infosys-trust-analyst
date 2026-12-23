# Trust Analyst

Trust Analyst is an offline-first tool for reviewing what management said on earnings calls. It is designed for evidence-led analyst work: source statements, revision histories, open questions, and a human review queue - not an autonomous management-trust score or financial advice.

## What you can do offline

- Open the curated Infosys v2 demonstration with source-backed commitments, revisions, investigations, and exact page/speaker/quote evidence.
- Index your own earnings-call PDFs with an explicit company, quarter, and management-speaker mapping.
- Generate conservative rule-based candidate leads for human review.
- Record `tracked`, `merged`, `investigated`, or `excluded` dispositions with reviewer reasons.
- Export JSON and Markdown reports that retain the source scope, evidence class, and coverage status.

New inputs are deliberately not given the curated Infosys verdicts. They begin as candidate discoveries and require human review. The app never automatically infers a delivered/failed commitment, independent corroboration, a complete claim universe, or an overall trust score.

## Windows CMD quickstart

```cmd
git clone https://github.com/Aarav2303/infosys-trust-analyst.git
cd infosys-trust-analyst
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m streamlit run app.py
```

If `python` is not on your Windows PATH, run the same commands with the full
path to your installed Python interpreter when creating `.venv`.

Choose **Curated Infosys v2 demo** in the dashboard. This works without an API key.

To create a portable demo export without starting the dashboard:

```cmd
trust-analyst demo --out workspace\demo_export
```

## Bring your own transcripts

1. Copy `sample\example_input_manifest.json` and replace its company, transcript path, quarter, and management-speaker list.
2. Generate a local review workspace:

```cmd
trust-analyst index --manifest my_manifest.json --workspace workspace\example_company
```

3. Inspect candidates in the dashboard by selecting **New transcript workspace** and entering `workspace\example_company`.
4. Add human dispositions to `workspace\example_company\dispositions.json`, then validate and export them:

```cmd
trust-analyst review --workspace workspace\example_company --dispositions workspace\example_company\dispositions.json
trust-analyst export --workspace workspace\example_company --out workspace\example_company\export
```

See [the acceptance checklist](docs/ACCEPTANCE_CHECKLIST.md) for expected outcomes and rejected-input behavior.

## Evidence and review rules

Every usable citation must identify a transcript passage ID, quarter, filename, page, speaker, and contiguous exact quote. The tool only accepts citations from declared management speakers. It distinguishes:

- **Management statement:** what a declared speaker said in the transcript.
- **Management-reported outcome:** still not independent corroboration.
- **Analyst inference:** must be identified as analysis, not hidden in a quote.
- **Independent corroboration:** unavailable in the transcript-only workflow unless a separately approved evidence source is added.

Coverage is intentionally conservative:

- no ledger -> `unknown_no_candidate_ledger`;
- unresolved material/unknown candidates -> blocked;
- cleared queue -> recall still unknown, so no completeness or release-ready claim.

## Optional provider discovery

Provider discovery is not installed, configured, or called by default. The dashboard has an explicit **Optional AI review** tab for either an OpenAI-compatible endpoint (including a Luna-configured endpoint) or Gemini. It sends one selected page packet only after you review the passages and tick consent.

- Model ID and OpenAI-compatible base URL are entered explicitly. They are not inferred from a key.
- The packet is capped at 8,000 bytes; output is capped at 768 tokens for up to two schema-constrained leads; the request timeout is 45 seconds; SDK retries and Gemini continuations are disabled.
- A password field is cleared after submission and never written. Alternatively, the app reads `OPENAI_API_KEY` or `GEMINI_API_KEY` only when the user submits a request; it never loads `.env`.
- Provider output is stored in a separate timestamped review workspace with packet, response, usage, rejections, and exact-citation checks. Only source-validated output becomes an **unreviewed** candidate queue; it cannot amend curated demo verdicts.
- A locally calculated estimate is shown only when you enter the current input/output rates for your own provider account. It is not a bill cap or invoice.

### One bounded Q2 FY27 benchmark

This is an API availability and citation-validation check, not a final test, recall measurement, completeness claim, or release approval. It uses only `data\Q2FY27-3.pdf`, page 4, and the declared management passage on that page.

```cmd
.venv\Scripts\python.exe -m pip install -e .[openai]
.venv\Scripts\python.exe -m streamlit run app.py
```

In the dashboard select **Curated Infosys v2 demo** → **Optional AI review** → **Prepare the local Q2 FY27 page 4 benchmark**. Confirm the page/passages shown, select **OpenAI-compatible (Luna)**, enter the model and endpoint documented for your account, optionally enter current token rates, enter the key only in the private password field, tick consent, and press **Send one bounded request** once. Review the saved run folder before treating any output as a candidate. For Gemini, install `-e .[gemini]` instead and choose **Gemini**; no model availability or pricing is assumed.

To diagnose the benchmark locally without a provider call, run:

```cmd
.venv\Scripts\python.exe tools\diagnose_q2fy27_benchmark.py
```

It should print a JSON array containing `Q2FY27:4:1`, `Jayesh Sanghrajka`, and `management: true`. The parser scans page 3 to retain the speaker hand-off, but exposes only page 4 in this benchmark index.

For a JSON-first, one-request benchmark without the dashboard, use the optional runner. It asks for the key through a hidden terminal prompt and writes the same separately attributable JSON run folder. Replace the model and endpoint only with values documented for Aarav's account:

```cmd
.venv\Scripts\python.exe tools\run_q2fy27_benchmark.py --provider openai --model gpt-6-luna --base-url https://api.openai.com/v1 --confirm SEND
```

This is one page, one request, and no retry. It prints a JSON summary and saves packet, response, usage, validation checks, and an unreviewed candidate queue under `workspace\provider_runs`. Do not use it as a completeness or release test.

Do not add keys to the repository. `.env`, Streamlit secrets, private workspaces, cached outputs, and key files are ignored.

## Legacy v1 material

`src/`, `output/`, and the original report are retained for history. They are legacy v1 artifacts and are not a validated release of this product. In particular, they use a broader mixed-document/LLM workflow and an overall rating that v2 intentionally does not reproduce. See [legacy notes](docs/LEGACY_V1.md).

## Validation

Reviewable tests are included but have not been executed as part of this release-candidate work:

```cmd
.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

No model request, paid API call, or financial recommendation is required to use the offline product.
