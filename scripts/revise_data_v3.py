"""Targeted AI review corrections; preserve originals and human attestations."""
import hashlib
import json
import shutil
from datetime import date
from pathlib import Path
from scripts.build_data import DATA, digest, write_jsonl
from scripts.review_data import rows
from router.schema import call
from router.store import Store, render_result

MISSING = {
    "missing_city": {
        "msa": [
            "أريد موعدا للجوازات يوم {date}.",
            "هل توجد أوقات متاحة بتاريخ {date} لمراجعة الجوازات؟",
            "أبحث عن موعد يوم {date}، ولم أحدد المدينة بعد.",
            "أحتاج زيارة مكتب الجوازات بتاريخ {date}.",
            "اعرض لي خيارات زيارة الجوازات يوم {date}.",
            "التاريخ المناسب لي هو {date}؛ أريد موعدا للجوازات.",
            "ساعدني في إيجاد موعد بتاريخ {date} لدى الجوازات.",
            "أخطط لمراجعة الجوازات يوم {date}. ما المعلومات الأخرى المطلوبة؟",
            "أرغب بالاطلاع على مواعيد الجوازات المتاحة بتاريخ {date}.",
            "لدي وقت لمراجعة مكتب الجوازات في {date}، لكن مكان الزيارة لم يتحدد."],
        "saudi": [
            "أبي موعد للجوازات يوم {date}.",
            "فيه وقت فاضي للجوازات بتاريخ {date}؟",
            "ودي أراجع الجوازات في {date}، المدينة ما قررتها.",
            "دور لي موعد جوازات يوم {date}.",
            "أبغى أشوف مواعيد الجوازات لتاريخ {date}.",
            "يناسبني {date}، وش باقي تحتاج عشان تشوف المواعيد؟",
            "ناوي أروح الجوازات بتاريخ {date}.",
            "عندكم موعد للجوازات في {date}؟",
            "خلنا نشوف وقت للجوازات يوم {date}، ما قلت لك المدينة للحين.",
            "فاضي بتاريخ {date} وبمر الجوازات؛ بأي مدينة؟ للحين ما اخترت."]},
    "missing_date": {
        "msa": [
            "أريد موعدا للجوازات في {city}.",
            "ما المواعيد المتاحة لمراجعة الجوازات في {city}؟",
            "أبحث عن موعد في {city}، ولم أحدد اليوم بعد.",
            "أحتاج زيارة مكتب الجوازات في {city}.",
            "هل يمكنك مساعدتي في إيجاد موعد للجوازات بمدينة {city}؟",
            "اعرض لي خيارات زيارة الجوازات في {city}.",
            "أرغب بمراجعة الجوازات في {city}، والتاريخ لم يتحدد.",
            "مدينتي {city} وأحتاج موعدا لدى الجوازات.",
            "أود الاطلاع على مواعيد الجوازات في {city} قبل تحديد اليوم.",
            "مكان المراجعة الذي اخترته هو {city}؛ ما المعلومات اللازمة للبحث عن وقت للزيارة؟"],
        "saudi": [
            "أبي موعد للجوازات في {city}.",
            "وش المتاح عند جوازات {city}؟",
            "ودي أراجع الجوازات في {city}، ما حددت اليوم.",
            "دور لي موعد بجوازات {city}.",
            "أبغى أشوف مواعيد الجوازات في {city}.",
            "أنا في {city} وأحتاج موعد للجوازات.",
            "فيه مواعيد لجوازات {city}؟ ما اخترت تاريخ للحين.",
            "خلنا نرتب زيارة لجوازات {city}.",
            "ناوي أمر جوازات {city}، وش تحتاج مني؟",
            "مراجعة الجوازات بتكون في {city}؛ اليوم المناسب بعطيك إياه بعدين."]}}

SAUDI_REFERENCE = [
    "أبي {task} بس ناسي الرقم.", "ودي {task} وما عندي المرجع.",
    "ساعدني، أبي {task} والرقم أدوره بعدين.", "أبغى {task} بس ما كتبت لك المرجع.",
    "ممكن تساعدني؟ أبي {task}، لحظة أجيب الرقم.", "احتاج مساعدتك عشان {task} والمرجع مو معي.",
    "أبي {task}، ناسي مرجعه.", "وش تحتاج عشان أقدر {task}؟ ما عندي رقمه الحين.",
    "ودي {task} وبعطيك الرقم بعد شوي.", "عندي موعد مسجل وأبغى {task}؛ أي رقم تحتاج عشان توصله؟"]

def main():
    manifest=DATA/'revision_v3.json'
    if manifest.exists() or (DATA/'golden.freeze.json').exists():
        raise SystemExit('Already revised or golden frozen; do not overwrite')
    backup=Path('outputs/data-before-review-v3'); backup.mkdir(parents=True,exist_ok=False)
    for name in ('train.jsonl','validation.jsonl','golden.jsonl','reviews.csv'):
        shutil.copy2(DATA/name,backup/name)
    changes=[]
    for split in ('train','validation'):
        records=rows(split)
        for row in records:
            before=digest(row); reasons=[]; cat=row['category']
            family,variant=map(int,row['id'].split('-')[-2:])
            if cat in MISSING:
                args=json.loads(row['messages'][-1]['content'])['arguments']
                row['messages'][0]['content']=MISSING[cat][row['dialect']][family].format(**args)
                reasons.append('Replace unnatural missing-argument placeholder with natural Arabic')
            if cat=='missing_reference' and row['dialect']=='saudi':
                task='ألغي حجزي' if variant<2 else 'أشوف تفاصيل حجزي'
                row['messages'][0]['content']=SAUDI_REFERENCE[family].format(task=task)+(' لو سمحت.' if variant%2 else '')
                reasons.append('Use natural Saudi verbs in missing-reference request')
            if cat=='book':
                # The old preamble showed one slot although the simulator returns three.
                action=json.loads(row['messages'][1]['content'])
                db=Store(today=date(2026,12,8))
                result=db.execute(action,'draft'); db.db.close()
                row['messages'][2]['content']='نتيجة أداة موثوقة من التطبيق: '+json.dumps(result,ensure_ascii=False)
                row['messages'][3]['content']=json.dumps({'type':'answer','message':render_result(result)},ensure_ascii=False)
                reasons.append('Match offered-slot tool result and answer to actual simulator')
            if digest(row)!=before:
                changes.append({'id':row['id'],'split':split,'before_sha256':before,'after_sha256':digest(row),'reasons':reasons})
        write_jsonl(DATA/f'{split}.jsonl',records)
    golden=rows('golden')
    row=next(r for r in golden if r['id']=='gold-edge-08'); before=digest(row)
    row['fixture']={'city':'الرياض','date':'2026-12-09','slot':'S-0-2026-12-09-11',
        'reference':'DEMO-EDGE0008','booked':False,'offered':True}
    changes.append({'id':row['id'],'split':'golden','before_sha256':before,'after_sha256':digest(row),
        'reasons':['Supply the offered-slot context explicitly mentioned by the user']})
    replacements={'gold-edge-00':'المراجعة ستكون في الرياض. أحتاج ترتيب زيارة للجوازات ولكن يوم الزيارة لم يتحدد بعد.',
        'gold-edge-05':'ناوي أمر جوازات الرياض بكرة؛ تقدر تشوف لي وقت؟'}
    for row in golden:
        if row['id'] in replacements:
            before=digest(row);row['steps'][0]['user']=replacements[row['id']]
            changes.append({'id':row['id'],'split':'golden','before_sha256':before,'after_sha256':digest(row),
                'reasons':['Reduce lexical similarity to training clarification requests before golden freeze']})
    write_jsonl(DATA/'golden.jsonl',golden)
    manifest.write_text(json.dumps({'revision':'v3','date':'2026-12-12','reviewer_type':'AI','human_approval':False,
        'changes':changes,'hashes':{s:hashlib.sha256((DATA/f'{s}.jsonl').read_bytes()).hexdigest() for s in ('train','validation','golden')}},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Corrected {len(changes)} records; human ledger untouched until hash refresh.')

if __name__=='__main__':main()
