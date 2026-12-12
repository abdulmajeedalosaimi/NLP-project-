# Arabic service function-call dataset — DRAFT

**2026-12-12 workflow update:** the user authorized an AI-reviewed experimental
run with partial human review. `data/experimental.freeze.json` locks this version;
see `docs/EXPERIMENTAL_TRAINING.md`. The human-review requirements below still
define the separate human-reviewed path, not the authorized experiment.

## Composition and provenance

2,000 original AI-authored template-based conversations: 1,800 train, 200 validation.
Each split contains 50% MSA and 50% Saudi-phrased input. Eleven categories cover
requirements, steps, listing, booking, querying, cancellation, missing city, missing
date, missing references, ambiguity and unsupported requests. Dialogue content, tool calls, tool results
and Arabic responses are included. IDs, dates and all appointment records are synthetic.

The separate test file has 120 **draft** conversations: 80 supported workflows,
30 clarification/unsupported scenarios, and 10 adversarial scenarios. Wording is
authored separately from training templates, but is not independent human test
evidence yet. All human approval fields start empty. Review coverage is currently
**19 golden approvals at the 2026-12-12 AI-review checkpoint**; training and
validation are still pending human review. See `data/reviews.csv` and
`python -m scripts.review_data status` for current coverage.

The English Bitext dataset proposed originally is not used or translated. There is
no claim that Arabic outputs are translations of licensed Bitext examples.

## Sources and licensing

Revision 2 is documented in `data/revision_v2.json` and
`docs/PRETRAINING_REVIEW.md`. `data/draft_manifest.json` preserves the original
generator manifest; its hashes describe revision 1, not the current files.
`data/pretraining_audit.json` records current hashes and automated checks, not
human approval. Consult `python -m scripts.review_data status` for live coverage.

Revision 3 corrects 643 records after a full AI review. See
`docs/AI_REVIEW.md`, `data/revision_v3.json` and `data/ai_review.json` for
method, per-record hashes, corrections, deterministic replay and limitations.
AI review is recorded separately and does not grant human approval.

Official Absher service descriptions inform the three short Arabic service cards:
https://www.absher.sa/wps/wcm/connect/individuals/contents/individuals/eServices%2BUser%2BGuide/eServices/Passport-Services/
Accessed 2026-12-08. Cards are cautious paraphrases; this page does not establish a
complete current requirements checklist. The cards explicitly refer users to the
official source for details. Booking flows and slot availability are project-authored
simulations, not representations of Absher's backend or actual capacity.

No official text is licensed here under an invented open-data license. Rights to
official source content remain with its owners. The team must select and document
a license for its original dataset/code before publishing. AI assistance must be
disclosed. Qwen model licensing is distinct from dataset licensing.

## Splits and review

Request families, including their parameter substitutions, are kept wholly within
one split. The final wording family is held out for validation. Exact request and
family overlap checks run in `scripts.review_data`. Semantic template similarity
remains; these checks do not prove independence or comprehensive generalization.
Before final training, manually inspect nearest/semantically similar phrasing,
rewrite golden examples independently, review each target and source card, and
freeze the golden hash. Never adapt training examples using golden failures.

The ledger binds approval to each record's SHA-256, reviewer and explicit yes/no
decision. Modified records require re-review. Pilot runs are allowed on draft data
only to check the training infrastructure. Full training requires every record to
be approved and the golden set to be frozen. An approval field is an attestation,
not proof of reviewer identity; honest team review remains necessary.

## Training record

Messages use role/content objects. Assistant contents are serialized JSON actions:

```json
{"role":"user","content":"أبي أعرف خطوات تجديد الجواز."}
{"role":"assistant","content":"{\"type\":\"tool_call\",\"name\":\"get_service_info\",\"arguments\":{\"service\":\"passport_renewal\",\"topic\":\"steps\"}}"}
```

Trusted tool-result messages use a fixed application prefix and are inserted by the
orchestrator. They are not user authorization; the application separately tracks
genuine user messages for identifier/date provenance and requires UI confirmations.

## Limitations

Limited dialect variety, repeated syntax, fixed simulation cities, no real personal
records, no eligibility determination, and incomplete service requirements. Human
review should broaden natural language while preserving split independence. This
corpus is unsuitable as a production government-service dataset without further work.
