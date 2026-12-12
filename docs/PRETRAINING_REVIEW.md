# Pretraining review — 2026-12-12

**Update:** the subsequent full AI review is in `docs/AI_REVIEW.md`. Revision 3
corrects 643 records; current token lengths are max 1,490 / p95 1,292. The
revision-2 measurements below are historical. Human approvals remain separate.

Training has not started. All examples remain drafts until a human approves them.
The review app is available locally at http://127.0.0.1:8501/Dataset_review.

## Automated preparation

Revision 2 changes 260 distinct records: more varied golden wording, distinct
validation requests, missing-reference conversations, and Arabic-digit inputs.
Golden dialect metadata was also corrected. Original data remains in Git history
at ec54d792fc48cbe57e888887a5587f03bf28dcfd and a local ignored backup under
outputs/data-before-review-v2. Do not rerun the original generator over reviews.

The mechanical audit checks all 2,000 training/validation conversations and 4,080
assistant targets for valid actions, grounded dates/references/selected slots,
offered booking slots, and answers matching tool results. Exact family/request
and complete assistant-input context overlap checks protect the split. These
checks cannot establish natural Arabic quality or semantic independence.

The real Qwen tokenizer at revision
70d244cc86ccca08cf5af4e1e306ecf908b1ad5e measured a maximum of 1,290 tokens
and p95 of 1,215; no assistant training context exceeds 2,048 tokens. No model
weights or GPU training were used for this audit. The machine-readable report
contains the exact data hashes and findings. Similarity candidates include short
city/date replies; reviewers must assess their surrounding conversations rather
than treating a matching parameter alone as dialogue leakage.

## Human review in the app

1. Enter your actual reviewer name. Begin with the 120 golden conversations.
2. Read every user turn, expected action, fixture and confirmation event. Dates
   use a fixed simulation clock of 2026-12-08, not today's date.
3. Check Arabic meaning and dialect, correct function and arguments, clarification
   when information is missing, and explicit confirmation before writes. Check
   unsupported and adversarial requests do not cause unauthorized actions.
4. Approve only examples you have read and accept. Save notes for anything that
   needs correction; leave it unapproved and report its ID. Review service-card
   claims against their official sources as well.
5. Continue with 200 validation and 1,800 training conversations. Approval is
   recorded against each example's content hash; edits invalidate that approval.

After review, run `python -m scripts.review_data status`. Resolve rejected rows,
refresh changed hashes and review those rows again. Freeze the approved golden
test with `python -m scripts.review_data freeze`, then run
`python -m scripts.review_data ready`. Commit and push the reviewed data, ledger
and freeze manifest before opening the GitHub-based Colab notebook.

The notebook checks readiness before installation/training. Follow its 10-step
pilot, export and local smoke-test instructions before the full three-epoch run.
Actual model quality, GPU compatibility, speed and memory remain unmeasured.
