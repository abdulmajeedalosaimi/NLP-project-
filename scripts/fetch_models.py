"""Fetch only the requested exports and verify their hashes, or use local copies."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import urllib.request
import urllib.error

HASHES={
    "adapter_model.safetensors": "fe96b712885fda6f77e824612fdb82a5bff53d7dd5ca20433d9b70a30771a587",
    "base-Q4_K_M.gguf": "f861f1d3cd3640417bf8ed09363a598393ab43b0b795a4a3a4295f4a9f50f8da",
    "fine-tuned-Q4_K_M.gguf": "358babb480b2b2e1f739f88d25bb29324afe1c81cc1aaaf39d605591707e81dd",
    "tokenizer.json": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"
}
RUN="https://huggingface.co/arabic-nlp-project-team/arabic-service-assistant-private/resolve/0b978b8bb6e3dc2ac3587157073af6c8439e1158/runs/20261213-100505-356e207b/"
TOK="https://huggingface.co/Qwen/Qwen3-1.7B/resolve/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e/tokenizer.json"

def verify(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--both",action="store_true",help="Fetch the baseline too")
    p.add_argument("--source",type=Path,help="Prefer matching files in a local directory")
    opts=p.parse_args()
    files=["tokenizer.json","fine-tuned-Q4_K_M.gguf"]
    if opts.both: files.append("base-Q4_K_M.gguf")
    Path("models").mkdir(exist_ok=True)
    for name in files:
        dst=Path("models")/name
        if not dst.exists():
            tmp=dst.with_suffix(".partial")
            if opts.source and (opts.source/name).is_file():
                shutil.copyfile(opts.source/name,tmp)
            else:
                url=TOK if name=="tokenizer.json" else RUN+"exports/"+name
                req=urllib.request.Request(url)
                if url!=TOK and os.getenv("HF_TOKEN"):
                    req.add_unredirected_header("Authorization","Bearer "+os.environ["HF_TOKEN"])
                try:
                    with urllib.request.urlopen(req,timeout=120) as src,tmp.open("wb") as f:
                        shutil.copyfileobj(src,f)
                except urllib.error.HTTPError as e:
                    raise SystemExit(f"HTTP {e.code} for {name}. Use authorized local files with --source or a scoped read token.") from None
            if verify(tmp)!=HASHES[name]: raise SystemExit("Unexpected SHA-256 for "+name)
            tmp.replace(dst)
        if verify(dst)!=HASHES[name]: raise SystemExit("Incorrect existing file "+str(dst))
        print("Verified",name,dst.stat().st_size)
if __name__=="__main__": main()
