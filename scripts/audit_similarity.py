"""Candidate near-duplicate report for human review, not a claim of semantic independence."""
import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from scripts.review_data import rows

def canonical(text):
    text=re.sub(r"DEMO-[A-Za-z0-9]+|S-\d-\d{4}-\d\d-\d\d-\d+|\d{4}-\d\d-\d\d"," <VALUE> ",text)
    return re.sub(r"\s+"," ",text).strip()

def main():
    training={}
    for row in rows("train"):
        for message in row["messages"]:
            if message["role"]=="user" and not message["content"].startswith(("نتيجة أداة", "تم تأكيد")):
                training.setdefault(canonical(message["content"]),row["id"])
    report=[]
    for split in ("validation","golden"):
        checked=set()
        for row in rows(split):
            requests=[s["user"] for s in row["steps"] if "user" in s] if split=="golden" else [m["content"] for m in row["messages"] if m["role"]=="user" and not m["content"].startswith(("نتيجة أداة","تم تأكيد"))]
            for request in requests:
                query=canonical(request)
                if query in checked:continue
                checked.add(query)
                best=max(training,key=lambda t:SequenceMatcher(None,query,t,autojunk=False).ratio())
                score=SequenceMatcher(None,query,best,autojunk=False).ratio()
                if score>=0.8:report.append({"split":split,"id":row["id"],"candidate_train_id":training[best],"similarity":round(score,3),"request":query,"candidate":best})
    path=Path("data/similarity_review.json")
    path.write_text(json.dumps({"method":"character SequenceMatcher after identifier/date normalization; threshold 0.8","status":"human review required","candidates":report},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Flagged {len(report)} candidate pairs; inspect {path}.")

if __name__=="__main__": main()
