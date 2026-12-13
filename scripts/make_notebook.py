"""Rebuild the checked-in Colab notebook from readable cells."""
import json
from pathlib import Path

def main():
    cells=[]
    def markdown(s): cells.append({"cell_type":"markdown","metadata":{},"source":s.splitlines(keepends=True)})
    def code(s): cells.append({"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":s.splitlines(keepends=True)})
    markdown("# Arabic function-calling assistant: QLoRA on Colab\nSelect **Runtime → Change runtime type → T4 GPU**. This notebook is unexecuted. The pilot checks infrastructure only; this authorized experimental run uses frozen AI-reviewed data with partial human review. It is not a human-validated benchmark. Download outputs before ending the runtime.")
    markdown("## 1. Load the project directly from GitHub\nThis clones the public repository and records the exact commit. The AI replay, tokenizer audit and experimental freeze must already be committed and pushed. Human approvals remain separate. No ZIP upload or GitHub token is needed. Select a T4 GPU runtime; no paid plan is required, but GPU availability is not guaranteed.")
    code('''from google.colab import files
from pathlib import Path
import os, sys, subprocess, json
os.environ['USE_TF'] = '0'
os.environ['USE_FLAX'] = '0'
REPO = 'https://github.com/abdulmajeedalosaimi/NLP-project-.git'
REVISION = 'main'  # Set a full commit SHA here to reproduce an earlier reviewed run.
project = Path('/content/NLP-project')
if not project.exists():
    subprocess.run(['git','clone',REPO,str(project)],check=True)
else:
    actual = subprocess.check_output(['git','-C',str(project),'remote','get-url','origin'],text=True).strip()
    assert actual == REPO, 'Existing directory belongs to a different repository'
    dirty = subprocess.check_output(['git','-C',str(project),'status','--porcelain'],text=True).strip()
    assert not dirty, 'Preserve local changes before loading a different revision'
subprocess.run(['git','-C',str(project),'fetch','origin',REVISION],check=True)
subprocess.run(['git','-C',str(project),'checkout','--detach','FETCH_HEAD'],check=True)
os.chdir(project)
GIT_COMMIT = subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
print('Source commit:',GIT_COMMIT)
subprocess.run([sys.executable,'-m','scripts.review_data','status'],check=True)
subprocess.run([sys.executable,'-m','scripts.experimental_review','check'],check=True)
''')
    markdown("## 2. Install the pinned training dependencies\nIf Colab requests a runtime restart, restart it, then rerun the imports/change-directory and output-location cells. GPU packages are deliberately separate from local UI requirements.")
    code('''# Text-only model: remove Colab's optional audio/vision packages to avoid mismatched Torch extensions.
subprocess.run([sys.executable, '-m', 'pip', 'uninstall', '-y', 'torchvision', 'torchaudio'], check=True)
subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', 'requirements-train.txt'], check=True)
''')
    code('''from pathlib import Path
from google.colab import files
import os, sys, subprocess, json
os.environ['USE_TF'] = '0'
os.environ['USE_FLAX'] = '0'
os.chdir('/content/NLP-project')
import torch
assert torch.cuda.is_available(), 'Choose a GPU runtime'
print(torch.cuda.get_device_name())
subprocess.run([sys.executable, '-m', 'scripts.experimental_review', 'check'], check=True)
''')
    markdown("## Private Hugging Face checkpoint backups\nNo Google Drive mount is used. Create a Hugging Face write token and add it as a Colab secret named `HF_TOKEN` with notebook access, or enter it in the hidden prompt. Never paste it into a code cell. The repository is created under the authenticated account and must be private. Checkpoints upload synchronously after each save (pilot step 10; full run every 50 optimizer steps), including optimizer/scheduler/RNG state. A disconnect can lose work since the last completed upload. Upload failures stop training; existing local files remain. Remote checkpoints are retained, so monitor repository storage. Save the run ID and Git commit for recovery.")
    code('''from pathlib import Path
from datetime import datetime, timezone
from getpass import getpass
import os, uuid
from huggingface_hub import HfApi
from scripts.hub_backup import prepare_repo, restore, backup, run_path
try:
    from google.colab import userdata
    hf_token = userdata.get('HF_TOKEN')
except Exception:
    hf_token = getpass('Hugging Face write token (hidden): ')
if not hf_token:
    raise ValueError('A Hugging Face write token is required')
os.environ['HF_TOKEN'] = hf_token
del hf_token
hub = HfApi()
HF_REPO = hub.whoami()['name'] + '/arabic-service-assistant-private'
prepare_repo(hub, HF_REPO)
RESUME_RUN_ID = None  # Set an existing run ID to download its backups after a disconnect.
run_root = Path('/content/NLP-project/outputs/hf-backups')
if RESUME_RUN_ID:
    RUN_ID = RESUME_RUN_ID
    RUN_DIR = run_root / run_path(RUN_ID)
    if RUN_DIR.exists() and any(RUN_DIR.iterdir()):
        raise ValueError('Local run already exists; keep its files and reuse RUN_DIR instead of downloading over them')
    RUN_DIR = restore(hub, HF_REPO, RUN_ID, run_root)
else:
    RUN_ID = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:8]
    RUN_DIR = run_root / run_path(RUN_ID)
    RUN_DIR.mkdir(parents=True, exist_ok=False)
PILOT = RUN_DIR / 'pilot-adapter'
ADAPTER = RUN_DIR / 'adapter'
HUB_ARGS = ['--hub-repo', HF_REPO, '--hub-run-id', RUN_ID]
print('Private backup repository:', HF_REPO)
print('Save this run ID:', RUN_ID)
print('Local working directory:', RUN_DIR)
''')
    markdown("## 3. Ten-step pilot\nPermits draft data only for a smoke test. These outputs cannot be reported as final trained results. Running this cell again needs a new output path.")
    code("subprocess.run([sys.executable, '-m', 'scripts.train', '--pilot', '--experimental-ai-reviewed', '--output', str(PILOT)] + HUB_ARGS, check=True)\n")
    markdown("## 4. Build the pinned converter and quantizer\nPin llama.cpp to release **b7180**, and record the resolved commit. Use matching Windows release binaries for local inference. This downloads and builds open-source tools in the Colab runtime.")
    code('''llama = Path('/content/llama.cpp')
if not llama.exists():
    subprocess.run(['git','clone','--depth','1','--branch','b7180','https://github.com/ggml-org/llama.cpp',str(llama)],check=True)
revision = subprocess.check_output(['git','-C',str(llama),'rev-parse','HEAD'],text=True).strip()
print('Converter revision:',revision)
# b7180's aggregate requirements pin torch 2.6 / NumPy 1.26, conflicting with
# our training environment and Python 3.13. Qwen uses the bundled gguf-py.
subprocess.run([sys.executable,'-m','pip','install','--no-deps','-r','requirements-export-qwen.txt'],check=True)
subprocess.run([sys.executable,str(llama/'convert_hf_to_gguf.py'),'--help'],check=True)
subprocess.run(['cmake','-S',str(llama),'-B',str(llama/'build'),'-DGGML_CUDA=OFF','-DLLAMA_CURL=OFF'],check=True)
subprocess.run(['cmake','--build',str(llama/'build'),'--config','Release','-j','2','--target','llama-quantize'],check=True)
''')
    code('''subprocess.run([sys.executable,'-m','scripts.export_model','--adapter',str(PILOT),'--output','models/pilot',
                '--llama-cpp',str(llama),'--quantize-binary',str(llama/'build/bin/llama-quantize')],check=True)
files.download('models/pilot/model-Q4_K_M.gguf')
''')
    markdown("## 5. Local pilot check before full training\nOn Windows, run `llama-server -m <downloaded pilot GGUF> --host 127.0.0.1 --port 8080 -c 8192 --jinja`, then `python -m scripts.smoke_model`. The pilot may fail semantic routing; record whether the server loads and returns valid output. Do not claim a semantic pass if it fails. Full training begins only after local export/load feasibility is established.")
    markdown("## 6. Full experimental training\nThe AI review hashes and experimental freeze are checked again. Human review is incomplete and this limitation is recorded in run metadata. The run evaluates and saves every 50 optimizer steps, keeping the best validation-loss checkpoint and recent recovery checkpoints. Do not relabel AI review as human approval. For recovery, restore RUN_DIR/ADAPTER to the old run and set RESUME_CHECKPOINT to its `checkpoint-N` folder; code/data hashes must match.")
    code('''LOCAL_PILOT_VERIFIED = False  # Set True only after the exported pilot loads locally.
assert LOCAL_PILOT_VERIFIED, 'Complete the local pilot export/load check before full training'
RESUME_CHECKPOINT = None
command = [sys.executable,'-m','scripts.train','--experimental-ai-reviewed','--output',str(ADAPTER)] + HUB_ARGS
if RESUME_CHECKPOINT:
    command += ['--resume-from',str(RESUME_CHECKPOINT)]
subprocess.run(command,check=True)
print(json.loads((ADAPTER/'run.json').read_text()))
''')
    markdown("## 7. Final adapter export and baseline export\nExport both with the same pinned converter and Q4_K_M quantization. This may require several GB of disk/RAM. Training is a subprocess, so its GPU memory is released before CPU merge.")
    code('''subprocess.run([sys.executable,'-m','scripts.export_model','--adapter',str(ADAPTER),'--output','models/merged',
                '--llama-cpp',str(llama),'--quantize-binary',str(llama/'build/bin/llama-quantize')],check=True)
subprocess.run([sys.executable,'-m','scripts.export_baseline','--run',str(ADAPTER/'run.json'),'--output','models/base',
                '--llama-cpp',str(llama),'--quantize-binary',str(llama/'build/bin/llama-quantize')],check=True)
''')
    markdown("## 8. Back up final artifacts privately\nThe adapter is already backed up by the training script. This cell also uploads the final and baseline Q4_K_M GGUF files and export metadata to the same private run, then offers local downloads. No public publication happens. The ZIP contains the adapter, metadata and retained training checkpoints.")
    code('''import shutil
with (ADAPTER/'environment.txt').open('w') as environment:
    subprocess.run([sys.executable,'-m','pip','freeze'],stdout=environment,check=True)
backup(hub, HF_REPO, ADAPTER, run_path(RUN_ID, 'adapter'))
exports = RUN_DIR / 'exports'
exports.mkdir(exist_ok=True)
for source, name in [('models/merged/model-Q4_K_M.gguf','fine-tuned-Q4_K_M.gguf'),
                     ('models/base/model-Q4_K_M.gguf','base-Q4_K_M.gguf'),
                     ('models/merged/export.json','fine-tuned-export.json'),
                     ('models/base/export.json','base-export.json')]:
    shutil.copy2(source, exports / name)
backup(hub, HF_REPO, exports, run_path(RUN_ID, 'exports'))
shutil.make_archive('/content/trained-adapter','zip',ADAPTER)
files.download('/content/trained-adapter.zip')
files.download('models/merged/model-Q4_K_M.gguf')
files.download('models/base/model-Q4_K_M.gguf')
''')
    for i,cell in enumerate(cells): cell["id"]=f"cell-{i:02}"
    target=Path("notebooks/train_colab.ipynb");target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps({"cells":cells,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"},"accelerator":"GPU"},"nbformat":4,"nbformat_minor":5},ensure_ascii=False,indent=2),encoding="utf-8")

if __name__=="__main__": main()
