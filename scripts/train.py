"""Colab QLoRA training, explicit assistant-only loss with Qwen's non-thinking template."""
import argparse
import json
import time
from pathlib import Path
from router.schema import SYSTEM
from scripts.review_data import rows, check_review, check_frozen, audit

def tokenize_records(records, tokenizer):
    examples=[]
    for row in records:
        messages=[{"role":"system","content":SYSTEM}]+row["messages"]
        for index,message in enumerate(messages):
            if message["role"]!="assistant": continue
            prompt=tokenizer.apply_chat_template(messages[:index], tokenize=False, add_generation_prompt=True, enable_thinking=False)
            prefix=tokenizer.encode(prompt,add_special_tokens=False)
            target=tokenizer.encode(message["content"]+tokenizer.eos_token,add_special_tokens=False)
            if len(target)>1024: raise ValueError(f"Oversized target in {row['id']}")
            prefix=prefix[-(2048-len(target)):]
            examples.append({"input_ids":prefix+target,"attention_mask":[1]*(len(prefix)+len(target)),"labels":[-100]*len(prefix)+target})
    return examples

def main():
    p=argparse.ArgumentParser(); p.add_argument("--pilot",action="store_true"); p.add_argument("--output",default="outputs/adapter"); args=p.parse_args()
    audit()
    if not args.pilot:
        check_frozen(); check_review("train"); check_review("validation")
    import torch
    from huggingface_hub import model_info
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig, Trainer, TrainingArguments, DataCollatorForSeq2Seq, set_seed
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    if not torch.cuda.is_available(): raise SystemExit("QLoRA requires a CUDA GPU. Use the supplied Colab notebook.")
    set_seed(42)
    model_id="Qwen/Qwen3-1.7B"; revision=model_info(model_id).sha
    output=Path(args.output)
    if output.exists() and any(output.iterdir()): raise SystemExit("Choose an empty output folder to preserve earlier runs.")
    output.mkdir(parents=True,exist_ok=True)
    tokenizer=AutoTokenizer.from_pretrained(model_id,revision=revision)
    tokenizer.pad_token=tokenizer.eos_token
    model=AutoModelForCausalLM.from_pretrained(model_id,revision=revision,device_map={"":0},torch_dtype=torch.float16,
      quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16))
    model=prepare_model_for_kbit_training(model)
    model=get_peft_model(model,LoraConfig(r=16,lora_alpha=32,lora_dropout=0.05,bias="none",task_type="CAUSAL_LM",target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"]))
    model.config.use_cache=False
    training=rows("train"); validation=rows("validation")
    if args.pilot: training=training[:16]; validation=validation[:8]
    train_data=tokenize_records(training,tokenizer); val_data=tokenize_records(validation,tokenizer)
    settings=TrainingArguments(output_dir=str(output),num_train_epochs=3,max_steps=10 if args.pilot else -1,
      per_device_train_batch_size=1,gradient_accumulation_steps=16,per_device_eval_batch_size=1,
      learning_rate=2e-4,fp16=True,gradient_checkpointing=True,logging_steps=1 if args.pilot else 10,
      eval_strategy="steps" if args.pilot else "epoch",eval_steps=10 if args.pilot else None,
      save_strategy="steps" if args.pilot else "epoch",save_steps=10 if args.pilot else 500,
      load_best_model_at_end=True,metric_for_best_model="eval_loss",greater_is_better=False,
      save_total_limit=2,report_to="none",seed=42,data_seed=42)
    trainer=Trainer(model=model,args=settings,train_dataset=train_data,eval_dataset=val_data,
      data_collator=DataCollatorForSeq2Seq(tokenizer,padding=True,label_pad_token_id=-100),processing_class=tokenizer)
    start=time.perf_counter(); result=trainer.train(); elapsed=time.perf_counter()-start
    trainer.save_model(str(output)); tokenizer.save_pretrained(output)
    metrics={"status":"pilot_not_final" if args.pilot else "trained","base_model":model_id,"base_revision":revision,
      "training_conversations":len(training),"validation_conversations":len(validation),"assistant_targets":len(train_data),
      "elapsed_seconds":elapsed,"gpu":torch.cuda.get_device_name(),"peak_gpu_bytes":torch.cuda.max_memory_allocated(),
      "metrics":result.metrics,"settings":settings.to_dict()}
    (output/"run.json").write_text(json.dumps(metrics,indent=2,default=str),encoding="utf-8")
    print(json.dumps(metrics,indent=2,default=str))

if __name__=="__main__": main()
