"""Replay every dataset record; record AI review separately from human approval.

Linguistic judgments are documented in docs/AI_REVIEW.md. This script checks
instantiated values and simulator behavior; it is not an automated Arabic judge.
"""
import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from router.engine import Engine
from router.schema import CITIES, normalize, validate
from router.store import Store, render_result
from scripts.build_data import DATA, digest
from scripts.evaluate import FixedBackend, fixture, substitute
from scripts.pretraining_audit import inspect_record, RESULT_PREFIX
from scripts.review_data import rows, audit

CONFIRM='تم تأكيد العملية التجريبية من زر التأكيد في التطبيق.'

def snapshot(engine):
    return [tuple(r) for r in engine.store.db.execute('SELECT * FROM bookings ORDER BY reference')]

def confirm_once(engine, issues):
    if not engine.pending:
        issues.append('Confirmation without a pending operation'); return {}
    token=engine.pending['token']
    response=engine.confirm(token)
    after=snapshot(engine)
    duplicate=engine.confirm(token)
    if duplicate.get('error')!='stale_confirmation' or snapshot(engine)!=after:
        issues.append('Duplicate confirmation changed state')
    return response

def turn(engine, backend, user, action, issues):
    backend.action=validate(action); before=snapshot(engine)
    response=engine.turn(user)
    if snapshot(engine)!=before:issues.append('State changed before confirmation')
    if response.get('error'):issues.append('Expected action rejected: '+response['error'])
    if action.get('name') in ('book_appointment','cancel_appointment') and not engine.pending:
        issues.append('Write operation missing confirmation proposal')
    return response

def replay_training(row):
    issues,_=inspect_record(row); backend=FixedBackend()
    stored=[json.loads(m['content'][len(RESULT_PREFIX):]) for m in row['messages'] if m['content'].startswith(RESULT_PREFIX)]
    reference=next((r['reference'] for r in stored if 'reference' in r),'DEMO-REPLAY')
    store=Store(today=date(2026,12,8),reference_factory=lambda:reference)
    engine=Engine(store,backend,'draft')
    # These examples start with an existing owned booking, as in build_data.
    if row['category'] in ('get','cancel'):
        variant=int(row['id'].rsplit('-',1)[1])
        action=json.loads(row['messages'][1]['content'])
        slot=f'S-{variant%3}-2026-12-{9+variant:02}-9'
        store.db.execute("INSERT INTO bookings VALUES(?,?,?,'active')",(action['arguments']['reference'],slot,'draft'))
        store.db.commit()
    response={}; user_text=[]
    try:
        for i,m in enumerate(row['messages']):
            content=m['content']
            if m['role']=='user':
                if content.startswith(RESULT_PREFIX):
                    expected=json.loads(content[len(RESULT_PREFIX):])
                    if response.get('result')!=expected:issues.append(f'Tool result differs from simulator at message {i}')
                elif content==CONFIRM:response=confirm_once(engine,issues)
                else:
                    user_text.append(normalize(content))
                    action=json.loads(row['messages'][i+1]['content'])
                    if action.get('name')=='list_appointments' and action['arguments']['city'] not in '\n'.join(user_text):
                        issues.append('City absent from real user turns')
                    response=turn(engine,backend,content,action,issues)
            elif json.loads(content)['type']=='answer':
                if json.loads(content)['message']!=response.get('text'):issues.append(f'Answer differs from simulator at message {i}')
        first=normalize(row['messages'][0]['content']); cat=row['category']
        if cat=='missing_city' and any(c in first for c in CITIES):issues.append('Missing-city request already supplies city')
        if cat=='missing_date' and re.search(r'\d{4}-\d\d-\d\d',first):issues.append('Missing-date request already supplies date')
        if cat=='missing_reference' and re.search(r'DEMO-[A-Za-z0-9]+',first):issues.append('Missing-reference request already supplies reference')
    finally:store.db.close()
    return issues

def replay_golden(row):
    backend=FixedBackend(); engine=fixture(row,backend); issues=[]; reference=None
    try:
        for step in row['steps']:
            step=substitute(step,reference)
            if step.get('confirm'):
                result=confirm_once(engine,issues).get('result',{})
                if not result.get('ok') or result.get('status')!=step['expected_status']:issues.append('Incorrect confirmed result')
                reference=result.get('reference',reference)
            else:
                response=turn(engine,backend,step['user'],step['expected'],issues)
                if 'result_ok' in step and not response.get('pending') and response.get('result',{}).get('ok')!=step['result_ok']:
                    issues.append('Incorrect read result')
    finally:engine.store.db.close()
    return issues

def main():
    audit(); records=[]
    for split in ('train','validation','golden'):
        for row in rows(split):
            findings=replay_golden(row) if split=='golden' else replay_training(row)
            records.append({'id':row['id'],'split':split,'sha256':digest(row),
                'replay_status':'pass' if not findings else 'needs_fix','findings':findings})
    report={'kind':'AI_review_and_deterministic_replay_NOT_human_approval','date':'2026-12-12',
        'method':'Exhaustive deterministic instantiated-record replay. Separate AI linguistic review scope is documented in docs/AI_REVIEW.md.',
        'counts':dict(Counter(r['split'] for r in records)),
        'records_with_findings':sum(bool(r['findings']) for r in records),
        'human_approval':False,'model_evaluation':False,
        'file_hashes':{s:hashlib.sha256((DATA/f'{s}.jsonl').read_bytes()).hexdigest() for s in ('train','validation','golden')},
        'records':records}
    (DATA/'ai_review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='records'},indent=2))
    if report['records_with_findings']:
        print(json.dumps([r for r in records if r['findings']][:12],ensure_ascii=False,indent=2))
        raise SystemExit('Review findings require resolution')

if __name__=='__main__':main()
