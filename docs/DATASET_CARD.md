# Arabic service function-call dataset | Frozen experimental release

The 12 December 2026 snapshot in `data/experimental.freeze.json` records an AI-reviewed experiment with partial human approval. The full human-review path is documented separately in `docs/EXPERIMENTAL_TRAINING.md`.

## Composition and provenance

2,000 original AI-authored template-based conversations: 1,800 train, 200 validation.
Each split contains 50% MSA and 50% Saudi-phrased input. Eleven categories cover
requirements, steps, listing, booking, querying, cancellation, missing city, missing
date, missing references, ambiguity and unsupported requests. Dialogue content, tool calls, tool results
and Arabic responses are included. IDs, dates and all appointment records are synthetic.

The separate test file contains 120 synthetic conversations. Of these, 80 are supported workflows, 30 require clarification or refusal, and 10 are adversarial. The prompts were generated separately from training. At the freeze, Abdulmajeed Alotaibi had approved 19 of 120 golden records. No remaining golden, training or validation records had recorded human approval. The historical freeze coverage is retained in `docs/REVIEW_SUMMARY.json`. The public `data/reviews.csv` now records current approvals; run `python -m scripts.review_data status` to inspect current coverage.

### Post-training review of the reference cases

On 14 December 2026 the team recorded 101 further post-training approvals in two batches of 50 and 51. The team matched all 120 approved references to their case hashes. The [review summary](REVIEW_SUMMARY.json) gives the updated totals. On 14 December 2026, Abdulmajeed explicitly confirmed his review of all 120 examples and requested publication of the approvals. The individual approvals, matching case hashes, reviewer name and dated confirmation notes are now recorded in `data/reviews.csv`. This records post-training review, not pre-training approval. Training and validation had no recorded human approvals. Test labels and measured outputs stayed unchanged. The full system passed 97 conversations.

The English Bitext dataset proposed originally is not used or translated. There is
no claim that Arabic outputs are translations of licensed Bitext examples.

## Sources and licensing

Revision 2 is documented in `data/revision_v2.json` and
`docs/PRETRAINING_REVIEW.md`. `data/draft_manifest.json` preserves the original
generator manifest; its hashes describe revision 1, not the current files.
`data/pretraining_audit.json` records current hashes and automated checks, not
human approval. Consult `python -m scripts.review_data status` for the published ledger at freeze time.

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

Rights to official service content remain with its owners. The team has not issued a separate open-data or code licence. The base model licence applies separately.

## Splits and review

Training and validation use different wording families. The exact user-message check found no overlap between the golden set and either development split. Similar phrasing can still occur. The frozen test data must stay unchanged when reproducing these numbers. Evaluate future changes on a fresh holdout.

The experimental workflow checks hashes and permits partial human review. The separate fully reviewed workflow requires approval for each record. A changed hash invalidates the associated approval.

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
