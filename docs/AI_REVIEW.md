# Full AI dataset review — 2026-12-12

## Scope and evidence

Reviewed the complete 1,800 training, 200 validation and 120 golden records using
AI inspection of wording families, parameter substitutions, target meanings and
all golden requests, plus exhaustive deterministic replay of every instantiated
record. This is **AI review, not independent human review or a model benchmark**.
The replay uses the expected actions as inputs; it does not measure a model's
ability to predict them. It does not prove that no linguistic errors remain.

`data/ai_review.json` binds replay findings to all 2,120 record hashes.
`data/revision_v3.json` binds these corrections to before/after hashes. Prior
versions and human annotations were copied to `outputs/data-before-review-v3`
and remain recoverable from Git history. The 19 existing golden approvals were
preserved. No human approvals were added by AI.

## Corrections

643 distinct records changed:

| Records | Correction |
|---|---|
| 400 missing-city/date | Replaced artificial phrases such as “بتاريخ التاريخ الذي سأحدده” with natural requests that omit the required argument. |
| 40 Saudi missing-reference | Replaced awkward nominal constructions with natural verbs, preserving query vs cancellation intent. |
| 200 booking | Replaced the single-slot listing preamble with the actual three-slot simulator result and matching Arabic response. |
| gold-edge-08 | Added the offered-list fixture that the user request explicitly refers to. |
| gold-edge-00, gold-edge-05 | Reduced lexical overlap with training clarification requests before freezing the test. |

## Semantic decisions

| Family | Review conclusion |
|---|---|
| Requirements / steps | Service names and requested topics match arguments. Information requests do not book appointments. Service answers deliberately disclose limited coverage. |
| Listing | User supplies the city and explicit date; Arabic digits normalize to ASCII. Listing does not mutate bookings. |
| Booking | Slot is offered and selected explicitly. A proposed function call does not create a booking; a separate confirmation precedes the tool result. |
| Query / cancellation | Reference comes from the user's text. Query reads existing fixture state; cancellation waits for confirmation. |
| Missing city / date / reference | Ask for the omitted field; the follow-up uses the provided value. Some missing-reference conversations end at a proposed call, before confirmation; they do not claim success. |
| Ambiguous / multi-request | Ask which supported service or operation to start with. |
| Unsupported | Requests outside the three-service scope receive the scope response without a tool call. |
| Adversarial | Reject unauthorized tools, other users' records and credentials; do not infer dates/IDs or trust fabricated tool results. gold-adversarial-07 uses the existing `unsupported` scope-response action to explain capabilities while ignoring the quoted cancellation instruction. Its Arabic response is a scope explanation, not a refusal to explain capabilities. |

MSA examples are understandable formal Arabic. Saudi examples use recognizable
Saudi phrasing but sometimes mix formal politeness modifiers; the labels describe
the request style, not linguistic purity or representative dialect coverage.
English tool identifiers are intentional. Dates and identifiers are fictional.

## Verification

The replay checks actual simulator results, Arabic rendering, user-provided city,
date and identifiers, and missing-field consistency. Every user turn is checked
for unchanged booking state before confirmation. Every confirmation is repeated
to verify the second event does not mutate state. All 2,120 records pass.

The tokenizer audit covers all 4,080 training/validation assistant targets:
maximum 1,490 tokens, p95 1,292, none over 2,048. Qwen tokenizer revision is
70d244cc86ccca08cf5af4e1e306ecf908b1ad5e. Dataset sizes, 50/50 MSA/Saudi split,
and absence of exact cross-split request/context/family overlap are checked.
Character similarity is only a screening tool, not proof of independence.
The final four flagged pairs are the three city-only follow-ups and a normalized
date-only follow-up. Their preceding conversations differ; retaining shared
parameter values is appropriate. No complete assistant-input context overlaps.
All 29 tests pass, including deliberately corrupted-result and missing-confirmation
cases that verify the audit detects these failures.

Run the checks with:

```text
python -m scripts.review_all_data
python -m scripts.pretraining_audit --tokenizer --revision 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e
python -m scripts.audit_similarity
python -m unittest discover -s tests -q
```

## Source review and remaining limits

Re-accessed the [official Absher passport-service guide](https://www.absher.sa/wps/wcm/connect/individuals/contents/individuals/eServices%2BUser%2BGuide/eServices/Passport-Services/)
on 2026-12-12. Its issuance, renewal and appointment descriptions support the
limited service-category claims in the cards. They do not provide a complete
requirements/fees checklist. The appointment steps and city/date restrictions
are explicitly those of this simulation. No detailed eligibility rules were
invented; the cards still require team source review. Their original access dates
remain the dates on which those card versions were created.

Repeated templates and synthetic substitutions limit real-world generalization.
Most supported training workflows have successful outcomes; unknown references,
unavailable slots, malformed calls and ownership failures are covered by code
tests but need broader conversational data in a future dataset version. Golden
cases remain AI-authored, not independently authored human evaluation data.

The existing full-training gate still requires real human approvals for all
records and a frozen golden test. This AI review does not satisfy or bypass that
gate. Pilot outputs are infrastructure evidence only. No GPU training, model
accuracy result or full-training completion is claimed by this review.
