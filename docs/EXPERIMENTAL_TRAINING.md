# Authorized AI-reviewed experiment

On 2026-12-12 the user explicitly chose to proceed with AI-reviewed data instead
of waiting for complete human review. This changes the project workflow, not the
historical review record. Existing human approvals remain intact. Do not claim
that all examples were reviewed by humans or that the test is independently
human-validated. Dataset and model cards and the final report must disclose this.

## Frozen evidence

`data/experimental.freeze.json` locks train, validation and golden hashes for
this experiment and records the human-review snapshot. It is separate from the
human-reviewed `golden.freeze.json`. The experimental gate validates all 2,120
record hashes against the replay report, current file hashes against the
tokenizer audit, and absence of unresolved findings or oversized sequences.
Do not alter the test based on model results. Changed data requires a separately
documented experiment, not overwriting this freeze.

## Colab sequence

1. Open the repository's `notebooks/train_colab.ipynb` in Colab. Sign in if asked.
2. Select Runtime → Change runtime type → T4 GPU (subject to availability).
3. Run GitHub loading/readiness and dependency cells. Restart the runtime if
   requested and rerun the imports cell.
4. Authorize your Google Drive mount to save checkpoints in a new run directory.
5. Run the ten-step pilot, build the converter and export/download its GGUF.
6. Verify the pilot loads in local llama.cpp and run `scripts.smoke_model`.
   Only then set `LOCAL_PILOT_VERIFIED=True` in the full-training cell.
7. Run full training, export and download the adapter and final/base GGUF files.

Do not use Run all: the notebook intentionally pauses before full training for
the local pilot check. GPU training/export have not yet been demonstrated.

CLI training uses `--experimental-ai-reviewed`; without that explicit flag,
the human-review requirement remains in force for full training. `run.json` and
`provenance.json` identify the experimental review mode. Full experimental runs
use status `trained_experimental`; pilots retain `pilot_not_final`.

For each base/fine_tuned/full_system evaluation, add
`--experimental-ai-reviewed` to the README evaluation commands. Reports then
carry evidence status `ai_reviewed_experimental`. No performance is claimed
until actual model runs finish. Human semantic assessment remains a limitation.
