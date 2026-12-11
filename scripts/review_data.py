"""Review ledger and golden freeze. Approval must come from actual human reviewers."""
import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from scripts.build_data import DATA, digest

def rows(split):
    return [json.loads(line) for line in (DATA/f"{split}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]

def check_review(split):
    path=DATA/"reviews.csv"
    if not path.exists(): raise ValueError("Missing reviews.csv. Export the review ledger first.")
    with path.open(encoding="utf-8-sig",newline="") as f:
        ledger={r["id"]:r for r in csv.DictReader(f)}
    pending=[]
    for row in rows(split):
        r=ledger.get(row["id"],{})
        if r.get("approved")!="yes" or not r.get("reviewer", "").strip() or r.get("sha256")!=digest(row): pending.append(row["id"])
    if pending: raise ValueError(f"{split}: {len(pending)} unreviewed or changed records; first: {pending[:3]}")

def review_status():
    path=DATA/"reviews.csv"
    with path.open(encoding="utf-8-sig",newline="") as f: ledger={r["id"]:r for r in csv.DictReader(f)}
    result={}
    for split in ("train","validation","golden"):
        records=rows(split)
        approved=sum(ledger.get(row["id"],{}).get("approved")=="yes" and bool(ledger[row["id"]].get("reviewer","").strip()) and ledger[row["id"]].get("sha256")==digest(row) for row in records)
        result[split]={"total":len(records),"approved":approved,"pending":len(records)-approved}
    result["golden_frozen"]=(DATA/"golden.freeze.json").exists()
    return result

def check_frozen():
    path=DATA/"golden.freeze.json"
    if not path.exists(): raise ValueError("Freeze the human-reviewed golden set before full training.")
    frozen=json.loads(path.read_text(encoding="utf-8"))
    if frozen["sha256"]!=hashlib.sha256((DATA/"golden.jsonl").read_bytes()).hexdigest():
        raise ValueError("Golden data changed after freezing")
    check_review("golden")
    return frozen

def audit():
    train,val=rows("train"),rows("validation")
    if len(train)!=1800 or len(val)!=200 or len(rows("golden"))!=120: raise ValueError("Unexpected corpus sizes")
    if {r["family"] for r in train}&{r["family"] for r in val}: raise ValueError("Paraphrase family leakage")
    inputs=lambda rs:{r["messages"][0]["content"] for r in rs}
    # Booking preambles can repeat legitimately; compare the target request before assistant output.
    requests=lambda rs:{next(m["content"] for m in reversed(r["messages"]) if m["role"]=="user" and not m["content"].startswith(("نتيجة أداة", "تم تأكيد"))) for r in rs if not r["category"].startswith("missing")}
    if requests(train)&requests(val): raise ValueError("Exact train/validation request overlap")
    def contexts(records):
        return {json.dumps(row["messages"][:i],ensure_ascii=False,sort_keys=True) for row in records for i,m in enumerate(row["messages"]) if m["role"]=="assistant"}
    if contexts(train)&contexts(val):raise ValueError("Exact assistant-input context overlap across train/validation")
    all_train={m["content"] for r in train+val for m in r["messages"] if m["role"]=="user"}
    gold={s["user"] for r in rows("golden") for s in r["steps"] if "user" in s}
    if all_train&gold: raise ValueError("Exact golden overlap")
    return {"train":len(train),"validation":len(val),"golden":len(rows("golden")),"family_overlap":0,"exact_request_overlap":0,
      "warning":"Template-generated drafts share semantic patterns. Independent human rewriting and near-duplicate review are required."}

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("command",choices=["export","refresh","check","status","ready","freeze"]); args=parser.parse_args()
    if args.command=="status":
        print(json.dumps(review_status(),indent=2));return
    if args.command=="ready":
        audit()
        for split in ("train","validation","golden"):check_review(split)
        check_frozen()
        print("Human reviews and golden freeze verified. Ready for full training.");return
    if args.command=="refresh":
        path=DATA/"reviews.csv"
        with path.open(encoding="utf-8-sig",newline="") as f: ledger={r["id"]:r for r in csv.DictReader(f)}
        updated=[]
        for split in ("train","validation","golden"):
            for row in rows(split):
                old=ledger.get(row["id"],{})
                if old.get("sha256")!=digest(row):
                    old=dict(id=row["id"],split=split,sha256=digest(row),reviewer="",approved="no",notes="Changed record; requires review")
                updated.append(old)
        with path.open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=["id","split","sha256","reviewer","approved","notes"]); writer.writeheader();writer.writerows(updated)
        print("Updated changed hashes and cleared their approvals.")
        return
    if args.command=="export":
        path=DATA/"reviews.csv"
        if path.exists(): raise SystemExit("Review ledger already exists; preserve human annotations.")
        with path.open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=["id","split","sha256","reviewer","approved","notes"]); writer.writeheader()
            for split in ("train","validation","golden"):
                for row in rows(split): writer.writerow(dict(id=row["id"],split=split,sha256=digest(row),reviewer="",approved="no",notes=""))
        print("Review ledger exported. Only human reviewers should approve records.")
    elif args.command=="check": print(json.dumps(audit(),indent=2))
    else:
        audit(); check_review("golden")
        path=DATA/"golden.freeze.json"
        if path.exists(): raise SystemExit("Already frozen; do not overwrite.")
        path.write_text(json.dumps({"sha256":hashlib.sha256((DATA/"golden.jsonl").read_bytes()).hexdigest(),"frozen_at":datetime.now(timezone.utc).isoformat(),"count":120},indent=2),encoding="utf-8")
        print("Golden set frozen. Commit data, review ledger and freeze manifest before full training.")

if __name__=="__main__": main()
