# Curated demonstration and input format

`infosys_v2_curated_demo.json` is a frozen, human-reviewed demonstration snapshot based on public Infosys earnings-call transcripts. It is intentionally labelled as a curated sample; its conclusions, claim IDs, and materiality choices must not be applied to another company.

`example_input_manifest.json` is the portable format for a new company. A user must supply each local transcript path, an explicit quarter label, and the management speakers whose statements may be treated as management evidence. The offline app will generate review candidates only. It will not create commitment verdicts, an overall trust score, or an independent-corroboration claim.
