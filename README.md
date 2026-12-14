# Arabic Passport Appointment Assistant

An educational Arabic simulation for passport-service requests. It has no official integration. Use fictional data only.

[Hub model and card](https://huggingface.co/arabic-nlp-project-team/arabic-passport-qwen3-1.7b-lora) | [Local adapter setup](#run-the-published-adapter-locally) | [Evaluation](evidence/README.md) | [Dataset](docs/DATASET_CARD.md)

## Results on the frozen experiment

| Setting | Conversations | Exact call | Valid | Tool F1 | Action F1 |
| --- | --- | --- | --- | --- | --- |
| Untuned | 49/120   40.8% | 43/96 | 129/136 | 0.521 | 0.483 |
| Fine-tuned | 97/120   80.8% | 81/96 | 136/136 | 0.885 | 0.846 |
| Full system | 97/120   80.8% | 80/96 | 136/136 | 0.882 | 0.844 |

Of 120 conversations, 52 changed from failure to success and 4 changed from success to failure after fine-tuning. The full system passed 6 of 10 adversarial cases.

The unit of success is the whole conversation. Exact calls require all arguments. The first two settings use reference history. The last follows model actions through the controller. The pre-training snapshot records 19 approvals by Abdulmajeed Alotaibi. On 14 December 2026, the team supplied 101 more approvals after training (Ghassan Al-Ghaidani 50, Abdulrahman Alsalmi 51). The [review summary](docs/REVIEW_SUMMARY.json) covers all 120 reference cases. The [original ledger](data/reviews.csv) remains the pre-training record. The later individual decisions remain with the team. The test labels and scores are unchanged.

## Run the published adapter locally

From a clean clone, use Python 3.12 in PowerShell. The first launch downloads the pinned public Qwen3-1.7B base model, tokenizer and released LoRA adapter. It verifies both adapter files. The application processes messages on the computer. No account, private training archive or hosted inference endpoint is needed.

```powershell
py -3.12 -m venv .adapter-env
.\.adapter-env\Scripts\python.exe -m pip install -r requirements-adapter.txt
$env:NLP_LOCAL_MODEL="adapter"
.\.adapter-env\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

On Linux or macOS, use Python 3.12, activate a virtual environment, install the same requirements and run `NLP_LOCAL_MODEL=adapter python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false`. An NVIDIA GPU is preferable. CPU inference uses FP32 and requires extra memory and time. This PEFT route is for interactive use. Quantization can change predictions.

## Check the submitted scores without downloading weights

Run from the project root with Python 3.12. The three committed traces contain the full outputs for the same 120 synthetic conversations. The comparison script writes the metrics and the IDs that changed. The audit script recounts successful conversations, exact calls and class-level errors. The status command describes the published ledger at freeze time. The later batch totals appear separately in docs/REVIEW_SUMMARY.json.

```powershell
python -m scripts.compare_results evidence/base.json evidence/fine_tuned.json evidence/full_system.json --output outputs/rechecked.csv
python -m scripts.audit_submission --runs evidence --out outputs/recount
python -m scripts.review_data status
```

## Original quantized run on Windows with an NVIDIA GPU

Use Python 3.13 and a driver compatible with CUDA 13.0. Open PowerShell in a clean clone. Exact regeneration of the original model predictions requires the two GGUF exports from the separate team archive. Public adapter users can skip this section. The setup below reads the local copies and fetches the pinned public Qwen tokenizer. It verifies all three hashes.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.13.0 --index-url https://download.pytorch.org/whl/cu130
.\.venv\Scripts\python.exe -m pip install -r requirements-local.txt
.\.venv\Scripts\python.exe -m scripts.fetch_models --both --source "$HOME\Downloads"
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\run_model.cmd
```

Choose the trained model. The first load dequantizes the export to FP16. The optional rules setting is for smoke-testing the UI only. No external inference API is used. The trained model run uses greedy decoding and a shared system-prefix cache.

To repeat the live UI rehearsal in a temporary database, run `python -m scripts.rehearse` with the CUDA environment active. This writes outputs/rehearsal.json.

## Repeat the evaluation

Use an empty output folder. The evaluator refuses to overwrite evidence. The system clock is fixed at 8 December 2026 for the fixtures. The interactive app offers the next 14 days relative to today's local date.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate --experimental-ai-reviewed --device cuda --batch 5 --label base --model-file models/base-Q4_K_M.gguf --output outputs/gpu/base.json
.\.venv\Scripts\python.exe -m scripts.evaluate --experimental-ai-reviewed --device cuda --batch 5 --label fine_tuned --model-file models/fine-tuned-Q4_K_M.gguf --output outputs/gpu/fine_tuned.json
.\.venv\Scripts\python.exe -m scripts.evaluate --experimental-ai-reviewed --device cuda --batch 5 --label full_system --model-file models/fine-tuned-Q4_K_M.gguf --output outputs/gpu/full_system.json
.\.venv\Scripts\python.exe -m scripts.compare_results outputs/gpu/base.json outputs/gpu/fine_tuned.json outputs/gpu/full_system.json --output outputs/comparison.csv
```

For a matching archived run, install requirements-report.txt and run python -m scripts.build_report from the root. It verifies the evidence, checks the original measurements and writes a separate dated package. Use scripts.compare_results to compare a new experiment if its predictions differ.

The original freeze is tracked at [eecf1d9](https://github.com/abdulmajeedalosaimi/NLP-project-/commit/eecf1d908a6173791929b4e5b351ef3ea8ca4cd1). In the full system, 22 turns had a wrong decision and 2 more had the right tool with incorrect arguments. See [class counts](evidence/audit.json), [app rehearsal](evidence/rehearsal.json) and [presentation notes](docs/DEMO_SCRIPT.md).

## Team and sources

**Abdulmajeed Alotaibi** shared the project code and training files and reviewed 19 golden conversations. His assigned topics are the problem, Arabic data and fine-tuning.

**Ghassan Al-Ghaidani** covers tool calls, validation and booking confirmation. **Abdulrahman Alsalmi** set up Hub access and provided the local evaluation machine. The post-training review log records 50 approvals for Ghassan and 51 for Abdulrahman.

**Tools and sources.** ChatGPT and Codex supported data generation, code, checks, local evaluation and report drafting. Training used Transformers, PEFT and bitsandbytes. llama.cpp converted the weights. PyTorch ran inference, Streamlit displayed the interface and SQLite stored the appointments.

## Architecture

```mermaid
flowchart TD
 A["Arabic text and history"] --> B["Fine-tuned Qwen3 planner"]
 B --> C{"Validate JSON and evidence"}
 C -->|"Missing, unsupported or invalid"| D["Clarify, decline or retry"]
 C -->|"Read"| E["Card or SQLite lookup"]
 C -->|"Proposed write"| F{"User confirms?"}
 F -->|"Yes"| G["Session-scoped transaction"]
 F -->|"No"| H["No database change"]
 E --> I["Arabic result renderer"]
 G --> I
```

Only the Qwen3 planner is fine-tuned. It reads the Arabic prompt, tool descriptions and conversation history, then produces one JSON decision. Python checks the schema and verifies identifiers against the conversation. The controller executes permitted calls and renders the result in Arabic. An invalid request can trigger a clarification or refusal.

## Training and export

See notebooks/train_colab.ipynb, scripts/train.py, scripts/export_model.py, scripts/export_baseline.py and docs/runs/20261213-100505-356e207b. The original training settings and export record are preserved. All December 12 and 13 handoff documents describe earlier stages.

## Interactive check

Use the trained model option. Ask "ما متطلبات إصدار الجواز؟". Reset the session and request a slot in Riyadh on an explicit future ISO date within the next two weeks. Copy the supplied slot ID and write "احجز" followed by that ID. Confirm the pending operation. Reset again and try "ما مسار تجديد الجواز السعودي إلكترونيا؟" to inspect a topic error in the rehearsal. The test script uses a temporary database and the app stores synthetic appointments in runtime/demo.sqlite.

## Scope and limitations

All records are fictional. The service cards are short paraphrases. Dates must be supplied in the user's message, and identifiers must belong to the current flow. A new message clears pending confirmation. The app will not issue a passport or call an external booking service. See the [dataset card](docs/DATASET_CARD.md), [training procedure](docs/EXPERIMENTAL_TRAINING.md) and [model card](docs/MODEL_CARD.md). Human checks of response quality remain incomplete.

## Rebuild the evidence

Use the pinned runtime above. After evaluating all three settings, run `python -m scripts.audit_submission --runs outputs/gpu --out outputs/checks` from the root to recount decisions and verify the dataset, model hashes and F1. For an evidence-only report build with original timings, the committed JSON logs are sufficient. Use Windows with Arial installed. Set NLP_REPORT_HUB to the team's grading URL if using a separate release. The Hub archive requires read access.
