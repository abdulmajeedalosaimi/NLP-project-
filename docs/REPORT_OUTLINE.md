# Course report preparation — results pending

Team: Abdulmajeed Alotaibi, Ghassan Al-Ghaidani, Abdulrahman Alsalmi.
Confirm names, roles and actual contributions before submission.

## 1. Problem statement
Arabic speakers ask about passport services or fictional appointments. Inputs are
Arabic messages; outputs are clarification, validated tool calls and grounded Arabic
responses. Include one actual transcript from the implemented app.

## 2. System design
Use the README pipeline diagram. Follow one booking request through model prediction,
validation, explicit confirmation, SQLite transaction and response. Identify the
fine-tuned planner and deterministic response renderer separately.

## 3. Dataset
Use the dataset card, actual review ledger, source cards, split counts, licenses,
cleaning rules, template limitations, AI disclosure and one real JSONL record.

## 4. Golden test
Describe independent human review, frozen hash and commit, 120 conversation scenarios,
overlap checks and their limitations. Define conversation success and separately
explain the automated structural checks and human semantic review.

## 5. Models and fine-tuning
Populate from the completed run.json: exact base revision, parameters, QLoRA settings,
GPU, elapsed time, examples and Hub URL. No training has been completed yet.

## 6. Evaluation
Insert the CSV produced by compare_results and cite its three input runs. Report
baseline, fine-tuned and full-system outcomes, including regressions. Explain that
the component runs use gold history while full-system runs use actual model history.
Add measured local model memory and human semantic-review results.

## 7. Error analysis
Include confusion counts, false positives/negatives, two or three actual failures,
wrong-to-right/right-to-wrong changes and all ten adversarial outcomes. Do not use
invented failures or claim that deterministic unit tests establish model accuracy.

## 8. Running locally
Describe the actual Windows demo machine, GGUF quantization, model file size, measured
latency and memory. Show the trained model selected rather than rules mode.

## 9. Lessons learnt
Discuss measured gains or lack of gains, template-data limitations, Arabic/dialect
errors, confirmation design, source limitations and what the team would change.

## 10. Team and sources
Record actual member contributions and disclose AI-generated code/data. Cite official
sources and libraries. Add GitHub/Hub links only once published and verified.

Appendix: reproducibility commands, per-example results, review rubric and dataset card.
