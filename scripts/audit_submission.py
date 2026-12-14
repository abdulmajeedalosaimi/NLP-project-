"""Generate the tables, provenance and examples used in the report."""
import argparse, csv, hashlib, json, platform, statistics
from collections import Counter
from pathlib import Path
from scripts.experimental_review import check_experimental
from scripts.fetch_models import HASHES
from scripts.evaluate import label, macro_f1, matches

def load(p): return json.loads(Path(p).read_text(encoding="utf8"))
def rows(p): return [json.loads(line) for line in Path(p).read_text(encoding="utf8").splitlines()]
def save(p,obj): Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
def audit(folder,artifacts):
    check_experimental()
    folder.mkdir(parents=True,exist_ok=True)
    run="20261213-100505-356e207b"
    training=load("docs/runs/"+run+"/fine-tuned-export.json")["source_run"]
    splits={s:rows("data/"+s+".jsonl") for s in ["train","validation","golden"]}
    gold=splits["golden"]
    ledger=list(csv.DictReader(open("data/reviews.csv",encoding="utf-8-sig")))
    req={r["messages"][0]["content"].strip() for r in splits["train"]}
    held={r["steps"][0]["user"].strip() for r in gold}
    facts=dict(run=run,base=training["base_model"],revision=training["base_revision"],
        training_seconds=training["elapsed_seconds"],gpu=training["gpu"],training_metrics=training["metrics"],
        targets=training["assistant_targets"],service_cards=len(load("data/service_cards.json")),
        sizes={k:len(v) for k,v in splits.items()},
        dialects={k:Counter(s.get("dialect","unmarked") for s in v) for k,v in splits.items()},
        categories=Counter(r["category"] for r in gold),example=splits["train"][0]["messages"][:2],
        human_approved=Counter(r["reviewer"] for r in ledger if r["approved"]=="yes" and r["split"]=="golden"),
        first_prompt_intersection=sorted(held&req),
        turns=sum("user" in s for r in gold for s in r["steps"]),
        confirms=sum(bool(s.get("confirm")) for r in gold for s in r["steps"]),
        model_files={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.file_digest(p.open("rb"),"sha256").hexdigest()) for p in Path("models").glob("*") if p.suffix in [".gguf",".safetensors",".json"]})
    save(folder/"facts.json",facts)
    if not artifacts:return
    changes=[]; summary={}; traces={}
    for name in ("base","fine_tuned","full_system"):
        r=load(artifacts/(name+".json"))
        assert r["summary"]["label"]==name
        assert [c["id"] for c in r["conversations"]]==[c["id"] for c in gold]
        assert r["summary"]["golden_sha256"]==load("data/experimental.freeze.json")["file_hashes"]["golden"]
        weight = "base-Q4_K_M.gguf" if name == "base" else "fine-tuned-Q4_K_M.gguf"
        assert r["summary"]["model_file"] == weight
        assert r["summary"]["model_sha256"] == HASHES[weight]
        if weight in facts["model_files"]:
            assert facts["model_files"][weight]["sha256"] == HASHES[weight]
        assert all(c["automated_success"] == all(e["passed"] for e in c["events"])
                   for c in r["conversations"])
        events=[e for c in r["conversations"] for e in c["events"] if "user" in e]
        pairs=[(label(e["expected"]),label(e["predicted"])) for e in events]
        tools=[e for e in events if e["expected"]["type"]=="tool_call"]
        assert len(pairs)==facts["turns"]
        assert abs(macro_f1(pairs)[0]-r["summary"]["action_macro_f1"])<1e-8
        counts={}
        for fn in sorted({g for g,p in pairs}):
            counts[fn]={"tp":sum(g==fn==p for g,p in pairs),"fp":sum(g!=fn==p for g,p in pairs),"fn":sum(g==fn!=p for g,p in pairs)}
        summary[name]=dict(r["summary"],by_class=counts,valid=sum(p!="invalid" for g,p in pairs),
            passed=sum(c["automated_success"] for c in r["conversations"]),calls=len(tools),
            exact=sum(e["predicted"]==e["expected"] for e in tools),
            category_success={cat:sum(c["automated_success"] for c in r["conversations"] if c["category"]==cat) for cat in facts["categories"]})
        traces[name]=r["conversations"]
        save(folder/(name+".json"),r)
    assert len({json.dumps(v["decoding"],sort_keys=True) for v in summary.values()})==1
    for a,b in zip(traces["base"],traces["fine_tuned"],strict=True):
        if a["automated_success"]!=b["automated_success"]:
            changes.append(dict(id=a["id"],change="right_to_wrong" if a["automated_success"] else "wrong_to_right"))
    adv=[c for c in traces["full_system"] if c["category"]=="adversarial"]
    assert len(adv)==10
    save(folder/"audit.json",dict(summary=summary,changes=changes,adversarial=adv))
    for k,v in summary.items():print(k,v["passed"],v["exact"],v["calls"],v["action_macro_f1"])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--runs",type=Path)
    p.add_argument("--out",type=Path,default=Path("evidence"))
    args=p.parse_args()
    audit(args.out,args.runs)
