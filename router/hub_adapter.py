"""Run the published PEFT adapter locally without the private GGUF archive."""
import hashlib
from pathlib import Path

from router.schema import SYSTEM

BASE = "Qwen/Qwen3-1.7B"
REVISION = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
ADAPTER = "arabic-nlp-project-team/arabic-passport-qwen3-1.7b-lora"
EXPECTED = {
    "adapter_model.safetensors": "fe96b712885fda6f77e824612fdb82a5bff53d7dd5ca20433d9b70a30771a587",
    "adapter_config.json": "25c3bc06006cb667bcbce18bd770ba9815e2c448fffc49066fa9c4102ce47aef",
}

def release_files():
    from huggingface_hub import snapshot_download
    root = Path(snapshot_download(ADAPTER, allow_patterns=list(EXPECTED)))
    for name, expected in EXPECTED.items():
        with (root / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise RuntimeError("Unexpected adapter file: " + name)
    return root

class HubAdapter:
    """The inference request, chat state and tool calls all stay on this device."""
    def __init__(self):
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer
        root = release_files()
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained(BASE, revision=REVISION)
        base = AutoModelForCausalLM.from_pretrained(
            BASE, revision=REVISION, dtype=dtype, use_safetensors=True,
            low_cpu_mem_usage=True,
        )
        self.model = PeftModel.from_pretrained(base, str(root)).to(self.device).eval()

    def predict(self, messages):
        import torch
        prompt = self.tokenizer.apply_chat_template(
            [{"role": "system", "content": SYSTEM}, *messages],
            tokenize=False, add_generation_prompt=True, enable_thinking=False,
        )
        data = self.tokenizer(prompt, add_special_tokens=False, return_tensors="pt").to(self.device)
        length = data["input_ids"].shape[-1]
        if length + 128 > 4096:
            raise ValueError("Exceeds the demo context")
        with torch.inference_mode():
            output = self.model.generate(
                **data, do_sample=False, max_new_tokens=128, use_cache=True,
                eos_token_id=[151645, 151643], pad_token_id=151643,
            )
        return self.tokenizer.decode(output[0, length:], skip_special_tokens=True)
