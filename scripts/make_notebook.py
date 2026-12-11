"""Rebuild the checked-in Colab notebook from readable cells."""
import json
from pathlib import Path

def main():
    cells=[]
    def markdown(s): cells.append({"cell_type":"markdown","metadata":{},"source":s.splitlines(keepends=True)})
    def code(s): cells.append({"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":s.splitlines(keepends=True)})
    markdown("# Arabic function-calling assistant: QLoRA on Colab\nSelect **Runtime → Change runtime type → T4 GPU**. This notebook is unexecuted. The pilot checks infrastructure only; full training requires human approvals and a frozen golden set. Download outputs before ending the runtime.")
    markdown("## 1. Upload the project ZIP\nRun `python -m scripts.package_project` locally, then upload `outputs/arabic-service-assistant.zip`. Upload your reviewed version for full training.")
    code('''from google.colab import files
from pathlib import Path
from zipfile import ZipFile
import os, sys, subprocess, json
uploaded = files.upload()
archive = next(name for name in uploaded if name.endswith('.zip'))
project = Path('/content/arabic-service-assistant')
project.mkdir(exist_ok=True)
with ZipFile(archive) as z:
    for member in z.infolist():
        destination = (project / member.filename).resolve()
        if not destination.is_relative_to(project.resolve()):
            raise ValueError('Unsafe archive path')
    z.extractall(project)
os.chdir(project)
print(project)
''')
    markdown("## 2. Install the pinned training dependencies\nIf Colab requests a runtime restart, restart it, then rerun the imports and change-directory cell without re-uploading. GPU packages are deliberately separate from local UI requirements.")
    code('''# Text-only model: remove Colab's optional audio/vision packages to avoid mismatched Torch extensions.
subprocess.run([sys.executable, '-m', 'pip', 'uninstall', '-y', 'torchvision', 'torchaudio'], check=True)
subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', 'requirements-train.txt'], check=True)
''')
    code('''from pathlib import Path
import os, sys, subprocess, json
os.chdir('/content/arabic-service-assistant')
import torch
assert torch.cuda.is_available(), 'Choose a GPU runtime'
print(torch.cuda.get_device_name())
subprocess.run([sys.executable, '-m', 'scripts.review_data', 'check'], check=True)
''')
    markdown("## 3. Ten-step pilot\nPermits draft data only for a smoke test. These outputs cannot be reported as final trained results. Running this cell again needs a new output path.")
    code("subprocess.run([sys.executable, '-m', 'scripts.train', '--pilot', '--output', 'outputs/pilot-adapter'], check=True)\n")
    markdown("## 4. Build the pinned converter and quantizer\nPin llama.cpp to release **b7180**, and record the resolved commit. Use matching Windows release binaries for local inference. This downloads and builds open-source tools in the Colab runtime.")
    code('''llama = Path('/content/llama.cpp')
if not llama.exists():
    subprocess.run(['git','clone','--depth','1','--branch','b7180','https://github.com/ggml-org/llama.cpp',str(llama)],check=True)
revision = subprocess.check_output(['git','-C',str(llama),'rev-parse','HEAD'],text=True).strip()
print('Converter revision:',revision)
subprocess.run([sys.executable,'-m','pip','install','-c','requirements-train.txt','-r',str(llama/'requirements.txt')],check=True)
subprocess.run(['cmake','-S',str(llama),'-B',str(llama/'build'),'-DGGML_CUDA=OFF','-DLLAMA_CURL=OFF'],check=True)
subprocess.run(['cmake','--build',str(llama/'build'),'--config','Release','-j','2','--target','llama-quantize'],check=True)
''')
    code('''subprocess.run([sys.executable,'-m','scripts.export_model','--adapter','outputs/pilot-adapter','--output','models/pilot',
                '--llama-cpp',str(llama),'--quantize-binary',str(llama/'build/bin/llama-quantize')],check=True)
files.download('models/pilot/model-Q4_K_M.gguf')
''')
    markdown("## 5. Local pilot check before full training\nOn Windows, run `llama-server -m <downloaded pilot GGUF> --host 127.0.0.1 --port 8080 -c 8192 --jinja`, then `python -m scripts.smoke_model`. The pilot may fail semantic routing; record whether the server loads and returns valid output. Do not claim a semantic pass if it fails. Full training begins only after local export/load feasibility is established.")
    markdown("## 6. Full reviewed-data training\nComplete actual team review, refresh edited hashes, and freeze/commit the golden set locally before uploading the reviewed project. This cell fails on unreviewed data. Do not change review approvals to bypass the gate.")
    code("subprocess.run([sys.executable,'-m','scripts.train','--output','outputs/adapter'],check=True)\n")
    markdown("## 7. Final adapter export and baseline export\nExport both with the same pinned converter and Q4_K_M quantization. This may require several GB of disk/RAM. Training is a subprocess, so its GPU memory is released before CPU merge.")
    code('''subprocess.run([sys.executable,'-m','scripts.export_model','--adapter','outputs/adapter','--output','models/merged',
                '--llama-cpp',str(llama),'--quantize-binary',str(llama/'build/bin/llama-quantize')],check=True)
subprocess.run([sys.executable,'-m','scripts.export_baseline','--run','outputs/adapter/run.json','--output','models/base',
                '--llama-cpp',str(llama),'--quantize-binary',str(llama/'build/bin/llama-quantize')],check=True)
''')
    markdown("## 8. Save artifacts\nThe downloaded ZIP contains the actual adapter and training metadata. Download both GGUF files separately. No Hub upload happens automatically.")
    code('''import shutil
subprocess.run([sys.executable,'-m','pip','freeze'],stdout=open('outputs/adapter/environment.txt','w'),check=True)
shutil.make_archive('/content/trained-adapter','zip','outputs/adapter')
files.download('/content/trained-adapter.zip')
files.download('models/merged/model-Q4_K_M.gguf')
files.download('models/base/model-Q4_K_M.gguf')
''')
    for i,cell in enumerate(cells): cell["id"]=f"cell-{i:02}"
    target=Path("notebooks/train_colab.ipynb");target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps({"cells":cells,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"},"accelerator":"GPU"},"nbformat":4,"nbformat_minor":5},ensure_ascii=False,indent=2),encoding="utf-8")

if __name__=="__main__": main()
