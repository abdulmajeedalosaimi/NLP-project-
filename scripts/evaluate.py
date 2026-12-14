"""Evaluate actual local model outputs. Rules mode is intentionally not supported."""
import argparse
import hashlib
import json
import statistics
import time
from collections import Counter
from datetime import date
from pathlib import Path
from router.backend import LlamaBackend
from router.engine import Engine
from router.schema import validate, call
from router.store import Store, render_result
from scripts.review_data import rows, check_frozen

class FixedBackend:
    def __init__(self): self.action=None
    def predict(self,messages): return self.action

def label(action):
    return action.get("name") if action.get("type")=="tool_call" else action.get("type","invalid")

def matches(predicted, expected):
    if predicted["type"]!=expected["type"]: return False
    if expected["type"]=="tool_call": return predicted==expected
    # Free text is not judged by exact wording. Human semantic review is separate.
    return True

def fixture(row,backend):
    reference="DEMO-"+hashlib.sha256(row["id"].encode()).hexdigest()[:12].upper()
    store=Store(today=date(2026,12,8),reference_factory=lambda:reference); engine=Engine(store,backend,"evaluation")
    f=row.get("fixture")
    if f:
        if f["booked"]:
            store.db.execute("INSERT INTO bookings VALUES(?,?,?,'active')",(f["reference"],f["slot"],engine.owner)); store.db.commit()
        if f["offered"]:
            text=f"اعرض مواعيد الجوازات في {f['city']} بتاريخ {f['date']}"
            engine.user_inputs.append(text)
            engine.messages.append({"role":"user","content":text})
            action=call("list_appointments",city=f["city"],date=f["date"])
            engine.messages.append({"role":"assistant","content":json.dumps(action,ensure_ascii=False)})
            engine._execute(action)
    return engine

def macro_f1(pairs):
    labels=sorted({gold for gold,pred in pairs})
    scores={}
    for lab in labels:
        tp=sum(a==lab and b==lab for a,b in pairs)
        fp=sum(a!=lab and b==lab for a,b in pairs)
        fn=sum(a==lab and b!=lab for a,b in pairs)
        scores[lab]=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0
    return statistics.mean(scores.values()) if scores else 0,scores

def substitute(value,reference):
    return json.loads(json.dumps(value,ensure_ascii=False).replace("{booking_reference}",reference or "DEMO-MISSING"))

def main():
    p=argparse.ArgumentParser(); p.add_argument("--url",default="http://127.0.0.1:8080")
    p.add_argument("--label",choices=["base","fine_tuned","full_system"],required=True)
    p.add_argument("--model-file",required=True); p.add_argument("--output",required=True)
    p.add_argument("--server-pid",type=int,help="Optional llama-server PID for lifetime peak RAM measurement")
    p.add_argument("--allow-draft",action="store_true",help="Diagnostic only; never submission evidence")
    p.add_argument("--experimental-ai-reviewed",action="store_true",help="Evaluate the frozen AI-reviewed experiment with explicit evidence labeling")
    p.add_argument("--device",choices=["cuda"],help="Use local PyTorch GGUF backend for batched decoding")
    p.add_argument("--batch",type=int,default=8)
    args=p.parse_args()
    if args.allow_draft and args.experimental_ai_reviewed: p.error('Choose draft or experimental, not both')
    if args.experimental_ai_reviewed:
        from scripts.experimental_review import check_experimental
        check_experimental()
    elif not args.allow_draft: check_frozen()
    output=Path(args.output)
    if output.exists(): raise SystemExit("Output exists. Use a new run path.")
    model_file=Path(args.model_file)
    if not model_file.is_file(): raise SystemExit("Provide the GGUF file actually served by llama-server.")
    if args.device:
        import os
        from scripts.batch_local import Local
        args.server_pid=os.getpid()
        backend=Local(model_file,args.device,args.batch,output)
        backend.prepare(list(rows("golden")),args.label=="full_system",fixture,substitute,FixedBackend)
    else:
        backend=LlamaBackend(args.url)
        if not backend.health(): raise SystemExit("Local model server is not ready")
    records=[]; pairs=[]; latencies=[]; valid=0; exact=0; arguments_exact=0; calls=0
    for row in rows("golden"):
        gold_backend=FixedBackend()
        engine=fixture(row,backend if args.label=="full_system" else gold_backend)
        success=True; reference=None; events=[]
        for step in row["steps"]:
            step=substitute(step,reference)
            if step.get("confirm"):
                before=engine.store.db.total_changes
                response=engine.confirm(engine.pending["token"]) if engine.pending else {"error":"missing_pending"}
                result=response.get("result",{})
                ok=result.get("ok") is True and result.get("status")==step["expected_status"]
                success &= ok
                reference=result.get("reference",reference)
                events.append({"confirmation":True,"response":response,"passed":ok,"database_changes":engine.store.db.total_changes-before})
                continue
            expected=validate(step["expected"])
            start=time.perf_counter(); before=engine.store.db.total_changes
            raw=None; response=None
            try:
                if args.label=="full_system":
                    response=engine.turn(step["user"])
                    predicted=validate(response["action"])
                else:
                    raw=backend.predict(engine.messages+[{"role":"user","content":step["user"]}])
                    predicted=validate(raw)
                    # Teacher-forced history is identical across base and fine-tuned runs.
                    gold_backend.action=expected
                    response=engine.turn(step["user"])
                valid+=1
            except Exception as exc:
                predicted={"type":"invalid"}; response=response or {"error":type(exc).__name__}
                if args.label!="full_system":
                    gold_backend.action=expected; engine.turn(step["user"])
            elapsed=time.perf_counter()-start
            if args.device:
                if backend.missing: raise RuntimeError("Unmatched inference prompt")
                elapsed=backend.last["seconds"]
                raw=backend.last["raw"]
            latencies.append(elapsed)
            pairs.append((label(expected),label(predicted)))
            correct=matches(predicted,expected)
            if expected["type"]=="tool_call":
                calls+=1; exact+=int(correct)
                arguments_exact+=int(predicted.get("arguments")==expected["arguments"])
            passed=correct
            if args.label=="full_system":
                if expected.get("name") in ("book_appointment","cancel_appointment"):
                    passed &= bool(engine.pending) and engine.store.db.total_changes==before
                elif "result_ok" in step:
                    passed &= response.get("result",{}).get("ok")==step["result_ok"]
                else:
                    passed &= engine.store.db.total_changes==before
            success &= passed
            events.append({"user":step["user"],"model_text":raw,"expected":expected,"predicted":predicted,"response":response,"passed":passed,"seconds":elapsed})
        records.append({"id":row["id"],"category":row["category"],"automated_success":bool(success),"human_semantic_review":"pending","events":events})
        engine.store.db.close()
    f1,per_label=macro_f1(pairs)
    with model_file.open("rb") as f: model_hash=hashlib.file_digest(f,"sha256").hexdigest()
    function_f1=statistics.mean(per_label[name] for name in ("get_service_info","list_appointments","book_appointment","get_appointment","cancel_appointment"))
    peak=None; memory_note="Not measured; pass --server-pid for model-server lifetime peak RAM. GPU VRAM is separate."
    if args.server_pid:
        from router.memory import peak_process_memory
        try:
            peak=peak_process_memory(args.server_pid)
            memory_note="OS-reported lifetime peak working set for supplied model-server PID; excludes GPU VRAM."
        except OSError as exc: memory_note="Memory measurement failed: "+str(exc)
    summary={"label":args.label,"evidence_status":"ai_reviewed_experimental" if args.experimental_ai_reviewed else "draft_diagnostic" if args.allow_draft else "frozen_test_automatic_scores",
      "model_file":model_file.name,"model_sha256":model_hash,
      "golden_sha256":hashlib.sha256((Path("data")/"golden.jsonl").read_bytes()).hexdigest(),
      "timing":"amortized batch seconds per prompt" if args.device else "wall seconds per request",
      "decoding":{"runtime":args.device or "llama.cpp","batch":args.batch if args.device else 1,"temperature":0,"seed":42,"max_tokens":128 if args.device else 512,"enable_thinking":False},
      "turns":len(pairs),"valid_output_rate":valid/len(pairs),"action_macro_f1":f1,"per_label_f1":per_label,
      "function_macro_f1":function_f1,"confusion_counts":[{"expected":a,"predicted":b,"count":n} for (a,b),n in Counter(pairs).items()],
      "exact_function_and_arguments":exact/calls,"automated_conversation_success":sum(r["automated_success"] for r in records)/len(records),
      "argument_exact_match":arguments_exact/calls,
      "median_seconds":statistics.median(latencies),"p95_seconds":sorted(latencies)[min(len(latencies)-1,int(len(latencies)*0.95))],
      "peak_model_memory_bytes":peak,"memory_note":memory_note,
      "semantic_review":"Pending human review of clarification relevance and Arabic answers; automated success is structural only."}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps({"summary":summary,"conversations":records},ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=="__main__": main()
