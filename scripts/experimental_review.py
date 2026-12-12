"""Explicit AI-reviewed experiment gate; never changes human review records."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from scripts.build_data import DATA, digest
from scripts.review_data import audit, rows, review_status

def hashes():
    return {s:hashlib.sha256((DATA/f'{s}.jsonl').read_bytes()).hexdigest() for s in ('train','validation','golden')}

def check_ai_review():
    audit()
    current=hashes()
    report=json.loads((DATA/'ai_review.json').read_text(encoding='utf-8'))
    if report.get('file_hashes')!=current or report.get('records_with_findings')!=0:
        raise ValueError('AI replay is stale or has unresolved findings')
    ledger={(r['split'],r['id']):r for r in report['records']}
    for split in current:
        for row in rows(split):
            checked=ledger.get((split,row['id']),{})
            if checked.get('sha256')!=digest(row) or checked.get('replay_status')!='pass' or checked.get('findings')!=[]:
                raise ValueError('Missing or changed AI replay: '+row['id'])
    token=json.loads((DATA/'pretraining_audit.json').read_text(encoding='utf-8'))
    if token.get('file_hashes')!=current or token.get('records_with_findings')!=0 or token.get('token_lengths',{}).get('over_2048')!=0:
        raise ValueError('Tokenizer/structural audit is stale, absent, or failing')
    return current

def check_experimental():
    current=check_ai_review()
    frozen=json.loads((DATA/'experimental.freeze.json').read_text(encoding='utf-8'))
    if frozen.get('review_mode')!='ai_reviewed_experimental' or frozen.get('file_hashes')!=current:
        raise ValueError('Experimental dataset changed after freezing')
    return frozen

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['freeze','check']);args=p.parse_args()
    if args.command=='freeze':
        current=check_ai_review(); path=DATA/'experimental.freeze.json'
        if path.exists():raise SystemExit('Experimental freeze already exists; do not overwrite')
        record={'review_mode':'ai_reviewed_experimental','human_review_complete':False,
            'authorization':'User explicitly authorized AI-reviewed experimental training in this chat on 2026-12-12.',
            'frozen_at':datetime.now(timezone.utc).isoformat(),'file_hashes':current,
            'human_review_snapshot':review_status(),
            'limitation':'AI-authored and AI-reviewed data; partial human review. Not an independently human-validated benchmark.'}
        path.write_text(json.dumps(record,indent=2),encoding='utf-8')
    check_experimental()
    print('Ready for AI-reviewed experimental training; human approvals are unchanged.')

if __name__=='__main__':main()
