"""Package only source/data needed by Colab; excludes models, env, private runtime and user documents."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

def main():
    root=Path(__file__).resolve().parents[1]
    output=root/"outputs"; output.mkdir(exist_ok=True)
    target=output/"arabic-service-assistant.zip"
    roots=[root/name for name in ("router","scripts","tests","data","notebooks","docs","pages",".streamlit")]
    files=[p for folder in roots for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    files += [root/name for name in ("app.py","README.md","requirements.txt","requirements-train.txt","requirements-lock.txt","run_demo.cmd",".gitignore")]
    with ZipFile(target,"w",ZIP_DEFLATED) as z:
        for path in files: z.write(path,path.relative_to(root))
    print(target)

if __name__=="__main__": main()
