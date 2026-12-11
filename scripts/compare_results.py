import argparse
import csv
import json
from pathlib import Path

def main():
    p=argparse.ArgumentParser(); p.add_argument("runs",nargs=3); p.add_argument("--output",default="outputs/comparison.csv"); args=p.parse_args()
    runs=[json.loads(Path(path).read_text(encoding="utf-8")) for path in args.runs]
    if {r["summary"]["label"] for r in runs}!={"base","fine_tuned","full_system"}: raise SystemExit("Need one run of each label")
    if len({r["summary"]["golden_sha256"] for r in runs})!=1: raise SystemExit("Golden sets differ")
    if len({json.dumps(r["summary"]["decoding"],sort_keys=True) for r in runs})!=1: raise SystemExit("Decoding settings differ")
    fields=["label","evidence_status","valid_output_rate","action_macro_f1","function_macro_f1","argument_exact_match","exact_function_and_arguments","automated_conversation_success","median_seconds","p95_seconds","peak_model_memory_bytes"]
    output=Path(args.output); output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore"); writer.writeheader(); writer.writerows(r["summary"] for r in runs)
    by_label={r["summary"]["label"]:{c["id"]:c["automated_success"] for c in r["conversations"]} for r in runs}
    changes={"wrong_to_right":[],"right_to_wrong":[]}
    for key,old in by_label["base"].items():
        new=by_label["fine_tuned"][key]
        if old!=new: changes["wrong_to_right" if new else "right_to_wrong"].append(key)
    output.with_suffix(".changes.json").write_text(json.dumps(changes,indent=2),encoding="utf-8")
    print(output)

if __name__=="__main__": main()
