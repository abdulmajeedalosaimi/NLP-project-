---
language:
- ar
base_model: Qwen/Qwen3-1.7B
library_name: peft
pipeline_tag: text-generation
tags:
- qlora
- function-calling
- arabic
---
# Arabic passport appointment planner

مساعد تعليمي لتخطيط طلبات الجوازات بالعربية. كل الحجوزات وهمية ولا توجد صلة بمنصة أبشر. لا تدخل بيانات شخصية.

The adapter emits JSON actions for a local controller. Use the Arabic prompt from router/schema.py with thinking disabled. The controller validates slots, checks dates and requires a separate confirmation for booking or cancellation. The assistant cannot issue documents or transact on any official platform.

## Training

The starting point was Qwen/Qwen3-1.7B, approximately 1.7 billion parameters, at revision `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`. The experiment ran on a Tesla T4 in Google Colab for 21,261.88 seconds, about 5 hours 54 minutes. The 1,800 training conversations produced 3,672 assistant targets.

QLoRA used 4-bit NF4 with double quantization, rank 16, alpha 32 and dropout 0.05. It targeted Q, K, V, output, gate, up and down projections. Training used three epochs, a learning rate of 0.0002, a per-device batch of one and 16 accumulation steps. Training loss was 0.00445. Task performance was measured independently on held-out requests.

## Evaluation

| Setting | Conversations | Exact call | Valid | Tool F1 | Action F1 |
| --- | --- | --- | --- | --- | --- |
| Untuned | 49/120   40.8% | 43/96 | 129/136 | 0.521 | 0.483 |
| Fine-tuned | 97/120   80.8% | 81/96 | 136/136 | 0.885 | 0.846 |
| Full system | 97/120   80.8% | 80/96 | 136/136 | 0.882 | 0.844 |

Of 120 conversations, 52 changed from failure to success and 4 changed from success to failure after fine-tuning. The full system passed 6 of 10 adversarial cases.

We froze all 120 test cases before training. Automated checks covered all 120, and Abdulmajeed Alotaibi approved 19 at that point. On 14 December 2026, the team recorded 51 post-training approvals under Abdulrahman Alsalmi and 50 under Ghassan Al-Ghaidani. The labels and scores did not change.

The data consist of template-generated Arabic dialogues. They include Modern Standard Arabic and Saudi phrasing. Repeated patterns, valid JSON with incorrect values, weak coverage of indirect requests, and incomplete independent review limit generalization. These structural results concern Q4_K_M exports in the specified local runtime. They do not certify factual or linguistic accuracy.

## Loading the root adapter

The adapter release contains adapter_config.json and adapter_model.safetensors at the root. Load Qwen/Qwen3-1.7B at the revision above with AutoModelForCausalLM. Attach the adapter with PeftModel.from_pretrained and use the base tokenizer. Do not treat unvalidated text as an executable action.

[Source, limitations and reproducible evaluation](https://github.com/abdulmajeedalosaimi/NLP-project-) | [Base licence](https://huggingface.co/Qwen/Qwen3-1.7B)
