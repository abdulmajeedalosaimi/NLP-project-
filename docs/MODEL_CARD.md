---
base_model: Qwen/Qwen3-1.7B
language:
- ar
library_name: peft
pipeline_tag: text-generation
tags:
- function-calling
- qlora
---
# Arabic service assistant adapter — NOT TRAINED YET

This is a model-card template. No adapter or measured model performance exists yet.
Replace this status only after actual training and export.

Base: Qwen3-1.7B (1.7B parameters), Apache-2.0 according to its official model card:
https://huggingface.co/Qwen/Qwen3-1.7B. Record the exact resolved base revision from
`run.json`. Preserve applicable base-model license/notice files when distributing
merged weights and confirm licensing of the team's adapter/data.

Intended use: a local educational Arabic function-calling assistant with fictional
appointments. Not affiliated with Absher. Not suitable for real government actions,
identity processing, eligibility decisions or authoritative requirements advice.

Training configuration: NF4 QLoRA, rank 16, alpha 32, dropout 0.05, learning rate
2e-4, effective batch 16, max length 2048, seed 42, up to three epochs, assistant-only
loss. Choose the lowest validation-loss checkpoint; do not select on the golden test.

Required fields after training: GPU, elapsed time, dataset review/freeze hashes,
training conversations and assistant-target counts, exact dependency versions,
adapter Hub URL, base revision, conversion revision, GGUF hash/size, local hardware,
latency, peak model memory, actual baseline/fine-tuned/system scores and failures.

Record limitations even if metrics improve. The deterministic application renderer
and confirmation safeguards are application components, not learned capabilities.
No benchmark target should be substituted for a measured score.

## Experimental review disclosure

The user authorized AI-reviewed experimental training on 2026-12-12 with only
partial human dataset review. This is not a fully human-reviewed dataset or an
independently human-validated benchmark. No trained model is available yet.
Future experimental artifacts must retain this limitation and their run metadata.
