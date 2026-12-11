"""Machine-checkable dataset audit, separate from human review attestations."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
from router.schema import normalize, validate, SYSTEM
from router.store import render_result
from scripts.review_data import rows, audit
from scripts.build_data import DATA, digest

RESULT_PREFIX="نتيجة أداة موثوقة من التطبيق: "

def inspect_record(row):
    findings=[]; user_text=[]; offered=set(); result=None; targets=0
    for i,message in enumerate(row["messages"]):
        text=message["content"]
        if message["role"]=="user":
            if text.startswith(RESULT_PREFIX):
                result=json.loads(text[len(RESULT_PREFIX):])
                offered.update(s["id"] for s in result.get("slots",[]))
            elif not text.startswith("تم تأكيد العملية"):
                user_text.append(normalize(text))
            continue
        if message["role"]!="assistant":findings.append(f"Unexpected role at {i}");continue
        action=validate(text);targets+=1
        if action["type"]=="answer":
            if result is None or action["message"]!=render_result(result): findings.append(f"Answer does not match tool result at {i}")
        elif action["type"]=="tool_call":
            args=action["arguments"]; joined="\n".join(user_text)
            for key in ("date","reference","slot_id"):
                if key in args and args[key] not in joined:findings.append(f"Ungrounded {key} at {i}")
            if "slot_id" in args and args["slot_id"] not in offered:findings.append(f"Unoffered slot at {i}")
    return findings,targets

def main():
    p=argparse.ArgumentParser();p.add_argument("--tokenizer",action="store_true");p.add_argument("--revision");p.add_argument("--offline",action="store_true");args=p.parse_args()
    report={"kind":"automated_audit_not_human_approval","counts":audit(),"records":[],"human_approval":False}
    tokenizer=None
    if args.tokenizer:
        from transformers import AutoTokenizer
        from huggingface_hub import model_info
        if args.offline and not args.revision:raise SystemExit("Offline audit needs the exact cached --revision")
        revision=args.revision or model_info("Qwen/Qwen3-1.7B").sha
        tokenizer=AutoTokenizer.from_pretrained("Qwen/Qwen3-1.7B",revision=revision,cache_dir="runtime/hf-cache",local_files_only=args.offline)
        report["tokenizer_revision"]=revision
    lengths=[];total_targets=0
    for split in ("train","validation"):
        for row in rows(split):
            issues,targets=inspect_record(row);total_targets+=targets
            report["records"].append({"id":row["id"],"split":split,"sha256":digest(row),"automated_findings":issues})
            if tokenizer:
                messages=[{"role":"system","content":SYSTEM}]+row["messages"]
                for index,message in enumerate(messages):
                    if message["role"]!="assistant":continue
                    prompt=tokenizer.apply_chat_template(messages[:index],tokenize=False,add_generation_prompt=True,enable_thinking=False)
                    length=len(tokenizer.encode(prompt,add_special_tokens=False))+len(tokenizer.encode(message["content"]+tokenizer.eos_token,add_special_tokens=False))
                    lengths.append(length)
    report["assistant_targets"]=total_targets
    report["records_with_findings"]=sum(bool(r["automated_findings"]) for r in report["records"])
    report["file_hashes"]={s:hashlib.sha256((DATA/f"{s}.jsonl").read_bytes()).hexdigest() for s in ("train","validation","golden")}
    if lengths:
        report["token_lengths"]={"max":max(lengths),"p95":sorted(lengths)[int(len(lengths)*.95)],"over_2048":sum(n>2048 for n in lengths),"targets":len(lengths)}
    path=DATA/"pretraining_audit.json"
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="records"},ensure_ascii=False,indent=2))
    if report["records_with_findings"]:raise SystemExit("Resolve automated findings before human approval or training.")

if __name__=="__main__":main()
