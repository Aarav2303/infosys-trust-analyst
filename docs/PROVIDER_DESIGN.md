# Optional provider design

The default application has no provider dependency and makes no network call. The live path is deliberately a bounded discovery aid, not an analyst replacement: a human selects a page and management passages, checks the packet, consents, then makes one request. A returned record must earn admission by matching the local transcript index exactly.

## Required boundaries

1. The user opts in and privately configures the provider, model, and (for OpenAI-compatible services) endpoint. The app neither loads nor writes a `.env` file.
2. The request names one to four source IDs, has one application-level request, sets SDK retries to zero/one attempt, caps the packet at 8,000 bytes and output at 768 tokens, and times out after 45 seconds. Gemini continuation is explicitly disabled.
3. The adapter saves request scope, selected sources, packet hash and text, model metadata, usage when returned, a user-rate estimate, raw response, rejections, and local citation checks in a separate timestamped folder. Credentials are omitted.
4. Every returned source ID, quarter, filename, page, speaker, and contiguous exact quote is checked against the selected local transcript index and its declared management mapping. Schema mismatches and fabricated citations are rejected.
5. A model result is an unreviewed candidate only. It contains a `provider_run_id`, has no verdict/status/score, and is saved in a new review queue without editing a curated demo or parent workspace. Human dispositions control export; queue clearance still does not establish recall or completeness.

## Supported adapters

- **OpenAI-compatible:** uses `OpenAI(api_key=..., base_url=..., max_retries=0, timeout=...)` and one Chat Completions request with strict JSON Schema output. The schema requires all citation and candidate fields, rejects extra fields, and limits output to two leads. The model ID and base URL remain configurable because neither is derivable from a credential. If a provider/model does not support strict schemas, that one request fails visibly; the app does not retry in JSON mode.
- **Gemini:** uses `google-genai` with `HttpRetryOptions(attempts=1)` and `GenerateContentConfig(automatic_continuation=False)`, so the app does not repeat a failed or continuation request. It asks for JSON but still performs its own local schema and evidence validation.

Both adapters treat transcript content as data and place that instruction in the system prompt. They use no tools, browsing, or function calls.

## Cost and usage

Provider rates are not embedded in the product. If the user enters current input and output USD-per-million-token rates, the UI calculates a pessimistic local estimate using one token per UTF-8 byte for the prompt plus the output-token cap. An optional personal estimate guard blocks the click when that estimate is larger. This cannot guarantee an account-level bill cap: pricing, processing, region, and provider-side behavior can differ. Returned usage is saved and displayed when the SDK supplies it.

## Bounded Q2 FY27 handoff

The curated benchmark manifest is [q2fy27_benchmark_manifest.json](../sample/q2fy27_benchmark_manifest.json). It names `Q2FY27-3.pdf`, page 4, and the explicit management-speaker mapping. Run it through the dashboard only after reviewing the selected passage. The exact Windows commands are in the [README](../README.md#one-bounded-q2-fy27-benchmark). It is intentionally a one-call availability/citation check, not a validation of discovery recall, analyst judgment, or release quality.

`MockProvider` supports fixtures without a key, a network call, or paid usage. Tests cover an accepted source-backed record and rejection of a mismatched page; they do not exercise a live provider.

Install only the provider extra you intend to use, for example `.venv\Scripts\python.exe -m pip install -e .[openai]` or `.venv\Scripts\python.exe -m pip install -e .[gemini]`. Installing an extra is not permission to call a provider; the explicit consent control still enforces the boundary.
