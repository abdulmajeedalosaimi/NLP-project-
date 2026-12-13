"""Merge an actual trained adapter and optionally convert using a supplied llama.cpp checkout."""
import argparse
import os
os.environ["USE_TF"] = "0"
os.environ["USE_FLAX"] = "0"
import json
import subprocess
import sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser(); p.add_argument("--adapter",required=True); p.add_argument("--output",required=True)
    p.add_argument("--llama-cpp"); p.add_argument("--quantize-binary"); args=p.parse_args()
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel
    adapter=Path(args.adapter); output=Path(args.output)
    run=json.loads((adapter/"run.json").read_text(encoding="utf-8"))
    if output.exists() and any(output.iterdir()): raise SystemExit("Output must be empty.")
    base=AutoModelForCausalLM.from_pretrained(run["base_model"],revision=run["base_revision"],torch_dtype=torch.float16,device_map="cpu")
    merged=PeftModel.from_pretrained(base,adapter).merge_and_unload()
    merged.save_pretrained(output,safe_serialization=True)
    AutoTokenizer.from_pretrained(adapter).save_pretrained(output)
    if args.llama_cpp:
        llama=Path(args.llama_cpp).resolve()
        converter=llama/"convert_hf_to_gguf.py"
        if not converter.is_file(): raise SystemExit("Missing llama.cpp converter")
        unquantized=output/"model-f16.gguf"; quantized=output/"model-Q4_K_M.gguf"
        subprocess.run([sys.executable,str(converter),str(output),"--outfile",str(unquantized),"--outtype","f16"],check=True)
        if not args.quantize_binary: raise SystemExit("Pass --quantize-binary to produce Q4_K_M.")
        subprocess.run([str(Path(args.quantize_binary).resolve()),str(unquantized),str(quantized),"Q4_K_M"],check=True)
        revision=subprocess.check_output(["git","-C",str(llama),"rev-parse","HEAD"],text=True).strip()
        (output/"export.json").write_text(json.dumps({"llama_cpp_revision":revision,"quantization":"Q4_K_M","source_run":run},indent=2),encoding="utf-8")
    print("Export completed. Run the local inference smoke test before using this model in the demo.")

if __name__=="__main__": main()
