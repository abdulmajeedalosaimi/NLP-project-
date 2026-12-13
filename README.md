# Arabic Function-Calling Service Assistant

An educational **Absher-inspired simulator**, not an official service or integration.
Arabic inputs (Modern Standard Arabic and Saudi phrasing) become validated function
calls. SQLite stores fictional appointments. Booking and cancellation require a
separate confirmation event enforced in application code.

## Current status

**Training and export completed (2026-12-13).** See
[the colleague handoff](docs/HANDOFF_2026-12-13.md) for verified Hugging Face
artifact paths, measured training facts and local evaluation commands. The final
adapter and both GGUFs are present in the private Hub repository. Local inference,
golden evaluation, the final report/video and teammate Hub access remain pending.

**Authorized experimental path (2026-12-12):** the user selected AI-reviewed
training with partial human review. The Colab notebook now uses
`scripts.experimental_review check` and `--experimental-ai-reviewed`. The
separate `data/experimental.freeze.json` locks all dataset hashes. Human
approvals are preserved, and the original human-reviewed CLI path remains
available. Outputs are labeled experimental; they are not independently
human-validated benchmark evidence. See `docs/EXPERIMENTAL_TRAINING.md`.

- Implemented: Arabic Streamlit chat, five tools, mock persistence, confirmation,
  local llama.cpp client, draft datasets, review/freeze gates, QLoRA training,
  adapter merge/export, evaluation and automated tests.
- **Not yet completed:** full human dataset review and human-reviewed golden freeze,
  local model checks, real model benchmarks, final report/video and teammate Hub access.
- The default rules mode tests the UI only. It is not a trained language model.
- Generated datasets contain repeated template patterns. They are drafts requiring
  team review and independent rewriting, especially the golden test.

## Run locally (Windows PowerShell)

Python 3.12 is recommended. From this project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

If the project environment is already installed, double-click `run_demo.cmd`.
`requirements-lock.txt` records the exact installed Windows UI dependency versions;
use it instead of `requirements.txt` to reproduce this tested environment.
Open http://localhost:8501. The browser displays a conspicuous rules-mode warning
until you select the local model. No API keys are required.

Try `أبي موعد للجوازات بالرياض` and then supply tomorrow's explicit ISO date.
Copy one displayed slot ID into `احجز <slot_id>`, then click the confirmation
button. Use the returned `DEMO-...` reference to query or cancel the booking.
Only the next 14 days and Riyadh, Jeddah and Dammam have mock slots.
Reloading the browser starts a new owner session; old references are not transferable.
The reset button clears only the current session's bookings and history.

## Architecture and protocol

```mermaid
flowchart LR
    U[Arabic message] --> M[Qwen3 1.7B / local llama.cpp]
    M --> V[Strict JSON validation and provenance checks]
    V --> C{Write operation?}
    C -->|Yes| A[Explicit UI confirmation]
    C -->|No| T[Read tool]
    A --> T
    T --> D[SQLite or sourced service card]
    D --> R[Deterministic Arabic response]
```

The model emits a single JSON action:

```json
{"type":"tool_call","name":"list_appointments","arguments":{"city":"الرياض","date":"2026-12-09"}}
```

Other action types are `clarification`, `unsupported`, and `answer`, each with a
`message` string. A direct model `answer` never executes an action. The production
workflow renders factual tool results with Arabic templates; it does not rely on
free-form generation to describe whether a booking succeeded. Training includes
tool-grounded answer examples for research, but the deployed answer renderer is
deterministic. Function definitions and Arabic system prompt live in `router/schema.py`.

The model never directly touches SQLite. Unknown tools, extra arguments, missing
arguments and invalid dates are rejected. Dates must occur in real user input;
booking IDs must have been offered and selected; references must be user-supplied.
A new user message invalidates a pending confirmation. Confirmation tokens are
single-use. SQL uses bound parameters and session ownership checks.

## Data, review and training

Draft files are already generated under `data/`. Do not regenerate over human work.
The generator uses whole request families for the 1,800/200 train/validation split,
with equal MSA/Saudi counts. The 120 golden drafts comprise 80 supported workflows,
30 clarification/unsupported cases and 10 adversarial cases.

```powershell
.\.venv\Scripts\python.exe -m scripts.review_data check
```

Review each JSONL conversation and annotate `data/reviews.csv` with a real reviewer
name and `approved=yes`. **Do not approve records that have not been read.**
You can also use the app's **Dataset review** sidebar page to inspect and approve
one example at a time. This records your name, record hash and review notes. After
editing a record, run `python -m scripts.review_data refresh`; it refreshes changed
hashes and clears their approval. Then review the changed records again. The
golden set should be independently rewritten/checked by a teammate who did not
author training examples. Do not tune on golden results.

```powershell
.\.venv\Scripts\python.exe -m scripts.review_data freeze
```

Commit the reviewed data, review ledger and freeze manifest before full training.
Detailed source descriptions and limitations are in `docs/DATASET_CARD.md`.
The completed AI review and 643 targeted corrections are documented in
`docs/AI_REVIEW.md`; all 2,120 records have deterministic replay reports.
The review page shows matching automatic checks separately from human approval.

Open [the training notebook in Colab](https://colab.research.google.com/github/abdulmajeedalosaimi/NLP-project-/blob/main/notebooks/train_colab.ipynb)
and select a CUDA GPU runtime. It clones this GitHub repository and records the
checked-out commit. Its experimental readiness gate checks current AI audit
results and frozen dataset hashes. The human-review instructions above remain
the requirements for a separately human-reviewed run.

The 10-step pilot is labeled **pilot_not_final** and checks infrastructure only.
Verify its GGUF locally before full training. The notebook saves checkpoints to
a private Hugging Face repository using your write token, every 50 optimizer
steps during full training. No Google Drive mount is used. Set `RESUME_RUN_ID`
to restore an uploaded run, then `RESUME_CHECKPOINT` to an existing checkpoint to
resume the same run; the script verifies matching provenance. GPU integration
and export are still untested until this pilot runs.

Training uses Qwen3-1.7B, non-thinking chat formatting, NF4 QLoRA, rank 16, alpha 32,
dropout 0.05, learning rate 2e-4, three epochs, 2,048-token sequences and effective
batch size 16. Loss applies only to assistant target tokens, including JSON calls.
The script expands conversations into assistant-turn training examples and records
both counts. The selected checkpoint has the lowest validation loss. The exact
base-model revision, runtime, GPU and settings are saved in `run.json`.

## Export and serve the actual model

Use the same pinned llama.cpp **b7180** checkout for baseline and fine-tuned exports. Record
its Git revision. Follow the official build instructions at
https://github.com/ggml-org/llama.cpp; install its converter requirements in the
Colab export environment using `requirements-export-qwen.txt` with `--no-deps`.
Do not install b7180's aggregate requirements: they pin Torch 2.6 and NumPy 1.26,
which conflict with this training environment/Python 3.13. The Qwen converter
uses llama.cpp's bundled `gguf-py`. This repository does not silently download executables.

```text
python -m scripts.export_model --adapter outputs/adapter --output models/merged --llama-cpp /path/to/llama.cpp --quantize-binary /path/to/llama-quantize
llama-server -m models/merged/model-Q4_K_M.gguf --host 127.0.0.1 --port 8080 -c 8192 --jinja
python -m scripts.smoke_model
```

The merged export requires more RAM/disk than the final quantized model. Verify a
pilot export and local smoke test before the full training run. For the baseline,
download the **same base revision** in `run.json`, convert it with the same
converter, and quantize it to Q4_K_M too. Keep both files and their hashes.

## Evaluation

Start llama-server with the baseline GGUF, run the base evaluation, then restart
with the fine-tuned GGUF and run the other two evaluations:

```text
python -m scripts.evaluate --label base --model-file models/base-Q4_K_M.gguf --output outputs/base.json
python -m scripts.evaluate --label fine_tuned --model-file models/merged/model-Q4_K_M.gguf --output outputs/fine_tuned.json
python -m scripts.evaluate --label full_system --model-file models/merged/model-Q4_K_M.gguf --output outputs/full_system.json
python -m scripts.compare_results outputs/base.json outputs/fine_tuned.json outputs/full_system.json
```

`--allow-draft` permits diagnostic runs only and marks results accordingly. Base and
fine-tuned component runs use the same gold conversation history. Full-system runs
use the model's actual state transitions and explicit confirmation events. Metrics
include valid JSON, action macro-F1, exact function-and-argument match, structural
conversation success and latency. Arabic/Persian digits and surrounding argument
whitespace are normalized; no fuzzy matching of dates, identifiers or service names.
Human review of clarification meaning and Arabic responses is still required;
automated structural success is not a substitute. Record model-server peak memory
using `--server-pid <llama-server process ID>`; it records the server's lifetime
peak working set and excludes GPU VRAM. A client measurement would not measure the model.

All evaluation fixtures use the fixed date **2026-12-08** so results do not drift.
The interactive demo instead uses the local computer date. Report 0.80 targets as
targets until real runs exist. No benchmark scores are fabricated in this repository.

## Tests and deliverables

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

See `docs/REPORT_OUTLINE.md`, `docs/DEMO_SCRIPT.md`, and `docs/MODEL_CARD.md` for
submission preparation. These are honest templates, not a finished report or model.
Before publication, fill in the team's GitHub/Hub destinations, actual contributions,
licensing decision and measured results. The supplied course guidelines specify
December 14, 2026 at 11:59 PM; use a 5–8 minute video to satisfy the tighter video
limit where the document gives both 5–10 and 5–8 minutes.
