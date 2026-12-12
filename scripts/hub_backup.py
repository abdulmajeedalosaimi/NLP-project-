"""Synchronous private-Hub backups of generated training artifacts only."""
import re
from pathlib import Path

def check_private(api, repo_id):
    if not api.repo_info(repo_id=repo_id,repo_type='model').private:
        raise ValueError('Backup repository is public. Choose a private repository; no files were uploaded.')

def prepare_repo(api, repo_id):
    api.create_repo(repo_id=repo_id,repo_type='model',private=True,exist_ok=True)
    check_private(api,repo_id)  # exist_ok does not make an existing public repo private.

def run_path(run_id, stage=None):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',run_id):
        raise ValueError('Invalid run ID')
    if stage is not None and stage not in ('pilot-adapter','adapter','exports'):
        raise ValueError('Invalid backup stage')
    return 'runs/'+run_id+('/'+stage if stage else '')

def backup(api, repo_id, folder, remote_path):
    if not re.fullmatch(r'runs/[A-Za-z0-9_-]{1,80}/(pilot-adapter|adapter|exports)',remote_path):
        raise ValueError('Backup path must be a run stage')
    check_private(api,repo_id)
    api.upload_folder(repo_id=repo_id,repo_type='model',folder_path=str(Path(folder)),
        path_in_repo=remote_path,
        allow_patterns=['*.json','*.safetensors','*.pt','*.bin','*.model','*.txt','*.gguf','*.md','*.jinja'],
        ignore_patterns=['.git/**','.cache/**','**/.cache/**','.env','**/.env','*token*secret*'],
        commit_message='Back up '+remote_path)
    print('Private Hub backup completed:',remote_path)

def restore(api, repo_id, run_id, local_root):
    from huggingface_hub import snapshot_download
    check_private(api,repo_id)
    prefix=run_path(run_id)
    files=api.list_repo_files(repo_id=repo_id,repo_type='model')
    if not any(p.startswith(prefix+'/') for p in files):raise ValueError('Run not found in backup repository')
    snapshot_download(repo_id=repo_id,repo_type='model',token=api.token,
        allow_patterns=[prefix+'/**'],local_dir=str(local_root))
    return Path(local_root)/prefix
