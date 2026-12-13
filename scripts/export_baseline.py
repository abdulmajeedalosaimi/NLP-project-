import argparse
import os
os.environ["USE_TF"] = "0"
os.environ["USE_FLAX"] = "0"
import json
import subprocess
import sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument("--run",required=True);p.add_argument("--output",required=True)
    p.add_argument("--llama-cpp",required=True);p.add_argument("--quantize-binary",required=True);args=p.parse_args()
    from huggingface_hub import snapshot_download
    run=json.loads(Path(args.run).read_text(encoding="utf-8")); out=Path(args.output)
    if out.exists() and any(out.iterdir()): raise SystemExit("Use an empty output directory")
    out.mkdir(parents=True,exist_ok=True)
    base=snapshot_download(run["base_model"],revision=run["base_revision"],allow_patterns=["*.json","*.safetensors","*.jinja","*.txt","*.model"])
    subprocess.run([sys.executable,str(Path(args.llama_cpp)/"convert_hf_to_gguf.py"),base,"--outfile",str(out/"model-f16.gguf"),"--outtype","f16"],check=True)
    subprocess.run([args.quantize_binary,str(out/"model-f16.gguf"),str(out/"model-Q4_K_M.gguf"),"Q4_K_M"],check=True)
    revision=subprocess.check_output(["git","-C",args.llama_cpp,"rev-parse","HEAD"],text=True).strip()
    (out/"export.json").write_text(json.dumps({"base_model":run["base_model"],"base_revision":run["base_revision"],"llama_cpp_revision":revision,"quantization":"Q4_K_M"},indent=2),encoding="utf-8")

if __name__=="__main__": main()
