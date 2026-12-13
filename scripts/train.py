"""Colab QLoRA training, explicit assistant-only loss with Qwen's non-thinking template."""
import argparse
import os
os.environ["USE_TF"] = "0"
os.environ["USE_FLAX"] = "0"
import json
import time
import hashlib
import subprocess
import random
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
            if len(prefix)+len(target)>2048:
                raise ValueError(f"Context exceeds 2048 tokens in {row['id']}; review it instead of silently dropping system instructions")
            examples.append({"input_ids":prefix+target,"attention_mask":[1]*(len(prefix)+len(target)),"labels":[-100]*len(prefix)+target})
    return examples

def main():
    p=argparse.ArgumentParser(); p.add_argument("--pilot",action="store_true"); p.add_argument("--output",default="outputs/adapter")
    p.add_argument("--resume-from",help="Existing checkpoint within the same output directory")
    p.add_argument("--experimental-ai-reviewed",action="store_true",help="Explicit AI-reviewed experimental run, not human-reviewed evidence")
    p.add_argument("--hub-repo",help="Private Hugging Face backup repository; authenticate via HF_TOKEN")
    p.add_argument("--hub-run-id",help="Unique backup run ID")
    args=p.parse_args()
    if bool(args.hub_repo)!=bool(args.hub_run_id):p.error('--hub-repo and --hub-run-id must be supplied together')
    hub=None
    if args.hub_repo:
        from huggingface_hub import HfApi
        from scripts.hub_backup import prepare_repo, backup, run_path
        hub=HfApi();prepare_repo(hub,args.hub_repo)
        remote_path=run_path(args.hub_run_id,'pilot-adapter' if args.pilot else 'adapter')
    audit()
    if args.experimental_ai_reviewed:
        from scripts.experimental_review import check_experimental
        check_experimental()
    elif not args.pilot:
        check_frozen(); check_review("train"); check_review("validation")
    import torch
    from huggingface_hub import model_info
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig, Trainer, TrainingArguments, DataCollatorForSeq2Seq, set_seed
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    if not torch.cuda.is_available(): raise SystemExit("QLoRA requires a CUDA GPU. Use the supplied Colab notebook.")
    set_seed(42)
    model_id="Qwen/Qwen3-1.7B"
    audit_path=Path("data/pretraining_audit.json")
    audited=json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else {}
    revision=audited.get("tokenizer_revision") or model_info(model_id).sha
    output=Path(args.output)
    if args.resume_from:
        checkpoint=Path(args.resume_from).resolve()
        if not checkpoint.is_dir() or checkpoint.parent!=output.resolve() or not checkpoint.name.startswith("checkpoint-"):
            raise SystemExit("Resume checkpoint must be a checkpoint-* directory inside the output folder")
    elif output.exists() and any(output.iterdir()): raise SystemExit("Choose an empty output folder to preserve earlier runs, or pass --resume-from.")
    output.mkdir(parents=True,exist_ok=True)
    provenance={"base_model":model_id,"base_revision":revision,"pilot":args.pilot,
      "review_mode":"ai_reviewed_experimental" if args.experimental_ai_reviewed else "draft_pilot" if args.pilot else "human_reviewed",
      "git_commit":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
      "data_hashes":{split:hashlib.sha256(Path(f"data/{split}.jsonl").read_bytes()).hexdigest() for split in ("train","validation","golden")}}
    if args.resume_from:
        previous=json.loads((output/"provenance.json").read_text(encoding="utf-8"))
        if previous!=provenance:raise SystemExit("Code, dataset or model revision changed; start a separate run instead of resuming.")
    else:(output/"provenance.json").write_text(json.dumps(provenance,indent=2),encoding="utf-8")
    tokenizer=AutoTokenizer.from_pretrained(model_id,revision=revision)
    tokenizer.pad_token=tokenizer.eos_token
    model=AutoModelForCausalLM.from_pretrained(model_id,revision=revision,device_map={"":0},torch_dtype=torch.float16,
      quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16))
    model=prepare_model_for_kbit_training(model)
    model=get_peft_model(model,LoraConfig(r=16,lora_alpha=32,lora_dropout=0.05,bias="none",task_type="CAUSAL_LM",target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"]))
    model.config.use_cache=False
    training=rows("train"); validation=rows("validation")
    if args.pilot:
        rng=random.Random(42)
        training=rng.sample(training, min(32,len(training)))
        validation=rng.sample(validation, min(16,len(validation)))
    train_data=tokenize_records(training,tokenizer); val_data=tokenize_records(validation,tokenizer)
    settings=TrainingArguments(output_dir=str(output),num_train_epochs=3,max_steps=10 if args.pilot else -1,
      per_device_train_batch_size=1,gradient_accumulation_steps=16,per_device_eval_batch_size=1,
      learning_rate=2e-4,fp16=True,gradient_checkpointing=True,logging_steps=1 if args.pilot else 10,
      eval_strategy="steps",eval_steps=10 if args.pilot else 50,
      save_strategy="steps",save_steps=10 if args.pilot else 50,
      load_best_model_at_end=True,metric_for_best_model="eval_loss",greater_is_better=False,
      save_total_limit=2,prediction_loss_only=True,report_to="none",seed=42,data_seed=42)
    callbacks=[]
    if hub:
        from transformers import TrainerCallback
        class PrivateBackupCallback(TrainerCallback):
            def on_save(self, args, state, control, **kwargs):
                # Synchronous: a failed upload stops the run instead of claiming recovery is safe.
                backup(hub,cli_repo,output,remote_path)
        cli_repo=args.hub_repo
        callbacks.append(PrivateBackupCallback())
        backup(hub,args.hub_repo,output,remote_path)
    trainer=Trainer(model=model,args=settings,train_dataset=train_data,eval_dataset=val_data,callbacks=callbacks,
      data_collator=DataCollatorForSeq2Seq(tokenizer,padding=True,label_pad_token_id=-100),processing_class=tokenizer)
    start=time.perf_counter(); result=trainer.train(resume_from_checkpoint=args.resume_from); elapsed=time.perf_counter()-start
    trainer.save_model(str(output)); tokenizer.save_pretrained(output)
    metrics={"status":"pilot_not_final" if args.pilot else "trained_experimental" if args.experimental_ai_reviewed else "trained","base_model":model_id,"base_revision":revision,
      "training_conversations":len(training),"validation_conversations":len(validation),"assistant_targets":len(train_data),
      "elapsed_seconds":elapsed,"gpu":torch.cuda.get_device_name(),"peak_gpu_bytes":torch.cuda.max_memory_allocated(),
      "metrics":result.metrics,"settings":settings.to_dict(),"provenance":provenance,"resumed_from":args.resume_from}
    (output/"run.json").write_text(json.dumps(metrics,indent=2,default=str),encoding="utf-8")
    if hub:backup(hub,args.hub_repo,output,remote_path)
    print(json.dumps(metrics,indent=2,default=str))

if __name__=="__main__": main()
