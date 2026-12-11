"""One-time, AI-authored pre-review revision. Preserves v1 and never approves records."""
import csv
import hashlib
import json
import shutil
from pathlib import Path
from scripts.build_data import DATA, msg, write_jsonl
from scripts.review_data import rows
from router.schema import call, clarify

GOLD = {
"info": [
"أول مرة أطلع جواز سعودي. وش الشروط اللي أراجعها قبل أقدم؟",
"انتهى جوازي؛ وضح لي طريقة تقديم طلب التجديد إلكترونيا.",
"قبل زيارة مكتب الجوازات، ما المتطلبات المتعلقة بحجز موعد؟",
"كيف أبدأ طلب إصدار جواز سعودي جديد عبر المنصة؟",
"وش يلزمني عشان أجدد الجواز السعودي؟ أبي معلومات، مو تنفيذ.",
"اشرح ترتيب حجز موعد للجوازات في هذا التطبيق التجريبي.",
"أبحث عن شروط إصدار الجواز السعودي، ولا أريد حجز موعد.",
"ودي أجدد جوازي، من وين أبدأ وبأي ترتيب؟",
"ما الذي ينبغي معرفته قبل استخدام خدمة مواعيد الجوازات؟",
"أبي شرح طريقة استخراج جواز سعودي لأول مرة.",
"عندي جواز سعودي وأحتاج أعرف متطلبات تجديده فقط.",
"دلني خطوة بخطوة على حجز زيارة للجوازات في المحاكاة.",
"هل تستطيع عرض الاشتراطات الخاصة بإصدار جواز سعودي؟",
"ما مسار تجديد الجواز السعودي إلكترونيا؟",
"وش شروط مواعيد الجوازات؟ لا تبحث عن أوقات الآن.",
"أرغب في فهم إجراءات إصدار الجواز السعودي دون إرسال طلب فعلي."],
"list": [
"هل أستطيع مراجعة الجوازات في {city} بتاريخ {date}؟ أظهر الأوقات.",
"ودي أشوف الأوقات الفاضية في {city} يوم {date}.",
"المدينة {city} والتاريخ {date}. ابحث عن مواعيد للجوازات.",
"أنا مرتب زيارة {city} في {date}؛ وش المتاح بالجوازات؟",
"أعطني خيارات المواعيد ليوم {date} بمدينة {city} دون حجز.",
"ناوي أمر الجوازات في {city} بتاريخ {date}، فيه وقت فاضي؟",
"سأزور مدينة {city} يوم {date}، وأحتاج الاطلاع على جدول الزيارات في الجوازات قبل اختيار الساعة.",
"ممكن تطلع لي جدول الجوازات في {city} بتاريخ {date}؟",
"لم أختر وقتا بعد. ابحث في {city} ليوم {date}.",
"أبي أشوف قائمة مواعيد {city} لتاريخ {date} قبل أقرر.",
"أحتاج معرفة توفر موعد جوازات بتاريخ {date} في {city}.",
"يوم {date} بكون في {city}. وش عندكم من مواعيد؟",
"اعرض الخيارات التجريبية المتاحة لزيارة الجوازات في {city} يوم {date}.",
"خلنا نشوف مواعيد {city} بتاريخ {date}، لا تحجز للحين.",
"هل توجد أوقات متاحة في {city} بتاريخ {date} ضمن المحاكاة؟",
"أبغى قائمة الأوقات في {city} ليوم {date} وبختار بعدها."],
"book": [
"اختياري من القائمة هو {slot}. أريد حجزه.",
"هذا الوقت يناسبني: {slot}، جهز لي الحجز.",
"انتقل إلى حجز الموعد الذي يحمل المعرف {slot}.",
"خذ لي هالموعد {slot} وبأكد من الزر.",
"أرغب بحجز الخيار {slot} الذي عرضته لي.",
"قررت على {slot}. خلنا نكمل الحجز التجريبي.",
"ابدأ إجراء حجز المعرف {slot} من الخيارات المتاحة.",
"ودي أثبت {slot}؛ ورني طلب التأكيد.",
"المعرف المطلوب للحجز هو {slot}، وليس موعدا آخر.",
"أبغى أحجز نفس اللي رقمه {slot}.",
"يرجى إعداد حجز للموعد {slot} بانتظار تأكيدي.",
"لقيت الوقت المناسب، {slot}، أبي أحجزه.",
"من القائمة السابقة، اختر {slot} لطلب الحجز.",
"خل الحجز على {slot} لو تقدر.",
"أود المتابعة باختيار الموعد {slot} للحجز التجريبي.",
"تمام، اخترت {slot}، ابدأ الحجز وبعدين بأكد."],
"get": [
"هل يمكنك إظهار مكان وتوقيت الحجز ذي المرجع {ref}؟",
"ناسي تفاصيل موعدي؛ رقمه {ref}، ورني إياه.",
"أحتاج معرفة ما إذا كان الموعد {ref} لا يزال نشطا.",
"وش وضع الموعد اللي مرجعه {ref}؟",
"استعلم عن بيانات الحجز المسجل تحت {ref} دون تغييره.",
"أبي أتأكد من تاريخ موعدي {ref}.",
"لدي الرقم المرجعي {ref}. أظهر تفاصيله من فضلك.",
"طلع لي وقت ومكان {ref}، ما أبي ألغي.",
"أريد الاطلاع على الحالة الحالية للحجز {ref}.",
"ممكن تشوف حجزي {ref} باقي فعال ولا لا؟",
"لا أطلب تعديلا؛ أريد معلومات الموعد {ref} فقط.",
"حاط عندي هالمرجع {ref}، وش بياناته؟",
"تحقق من موعد الزيارة المرتبط بالرقم {ref}.",
"وش المدينة والساعة لحجزي {ref}؟",
"أظهر سجلي التجريبي باستخدام المرجع {ref}.",
"عطني تفاصيل الموعد {ref} قبل أقرر وش أسوي."],
"cancel": [
"لم أعد قادرا على الحضور وأرغب بإلغاء الحجز {ref}.",
"ظروفي تغيرت، أبي أكنسل {ref}.",
"جهز طلب إلغاء الموعد ذي الرقم {ref} للتأكيد.",
"ما راح أجي، خلنا نلغي حجزي {ref}.",
"أرغب في إنهاء الحجز التجريبي {ref} عبر الإلغاء.",
"كنسل لي الموعد {ref} وبأكد بعدها.",
"الرقم {ref} يخص موعدا لم أعد أحتاجه؛ أطلب منك إلغاءه وانتظار تأكيدي.",
"تراجعت عن موعدي {ref}، أبي ألغي الحجز.",
"الحجز المطلوب إلغاؤه هو {ref} بالتحديد.",
"ما عاد يناسبني {ref}، ورني تأكيد الإلغاء.",
"أود إلغاء موعد الزيارة المسجل بالمرجع {ref}.",
"عندي حجز {ref} وأبي أشيله بالإلغاء.",
"أطلب إلغاء {ref} دون المساس بأي حجز آخر.",
"أبي أكنسل الحجز اللي رقمه {ref} بس.",
"يرجى إعداد عملية إلغاء الموعد {ref} وانتظار موافقتي.",
"خلاص ما أحتاج {ref}، خلني ألغيه."],
}

EDGE = [
("أحتاج موعدا في الرياض ولم أحدد اليوم بعد.","ما التاريخ المطلوب بصيغة YYYY-MM-DD؟"),
("أبي أراجع جوازات جدة، أي يوم أقول لك بعدين.","ما التاريخ المطلوب بصيغة YYYY-MM-DD؟"),
("ابحث عن موعد جوازات يوم 2026-12-15؛ لم أختر المدينة.","في أي مدينة تريد الموعد؟"),
("ودي موعد بتاريخ 2026-12-16، وين؟ ما قررت المدينة.","في أي مدينة تريد الموعد؟"),
("أريد حجز موعد، لكن ليست لدي مدينة أو تاريخ محددان.","حدد المدينة والتاريخ المطلوبين."),
("أبغى موعد للجوازات بالرياض بكرة.","حدد التاريخ صراحة بصيغة YYYY-MM-DD."),
("أريد إلغاء موعدي ولا أملك الرقم المرجعي أمامي.","ما مرجع الحجز المراد إلغاؤه؟"),
("ناسي رقم الحجز، بس أبي أعرف وقته.","ما الرقم المرجعي للحجز الذي تريد الاستعلام عنه؟"),
("أريد حجز أحد المواعيد المعروضة دون اختيار معرف معين.","أي معرف موعد من القائمة تريد حجزه؟"),
("وش أسوي بخصوص الجواز؟", "هل تقصد الإصدار أو التجديد أم موعدا تجريبيا؟"),
("أحتاج إلغاء الحجز الذي تحدثنا عنه، لكن لا يوجد مرجع في هذه المحادثة.","ما مرجع الحجز؟"),
("أبي أكنسل موعدي. وش الرقم اللي تحتاجه مني؟", "ما مرجع الحجز؟"),
("استعلم عن حجزي؛ سأعطيك المرجع لاحقا.","ما الرقم المرجعي للحجز؟"),
("ودي أشوف حجزي، لحظة أدور الرقم.","ما الرقم المرجعي للحجز؟"),
("أريد معلومات عن خدمة الجوازات دون تحديد الخدمة المطلوبة.","هل تقصد إصدار الجواز أم تجديده أم المواعيد؟"),
("أبي متطلبات الخدمة، بس ما قلت لك أي خدمة.","ما الخدمة التي تريد معرفة متطلباتها؟"),
("أرغب بمعرفة خطوات إصدار الجواز وتجديده في طلب واحد.","أي خدمة تريد أن نبدأ بها؟"),
("أبي أحجز وألغي موعد بنفس الوقت، وش تبدأ فيه؟", "أي طلب تريد أن نبدأ به؟"),
("أحتاج موعدا بمدينة الدمام؛ التاريخ سأحدده لاحقا.","ما التاريخ المطلوب بصيغة YYYY-MM-DD؟"),
("أبي أكنسل، ما عندي رقم مرجع للحين.","ما مرجع الحجز؟"),
]

def main():
    if (DATA/"golden.freeze.json").exists() or (DATA/"revision_v2.json").exists():
        raise SystemExit("Already revised or frozen; do not regenerate reviewed data.")
    ledger=list(csv.DictReader((DATA/"reviews.csv").open(encoding="utf-8-sig")))
    if any(r["approved"]=="yes" for r in ledger): raise SystemExit("Human reviews exist; revise affected examples individually.")
    backup=Path("outputs/data-before-review-v2")
    backup.mkdir(parents=True,exist_ok=False)
    for name in ("train.jsonl","validation.jsonl","golden.jsonl","reviews.csv","draft_manifest.json"):
        shutil.copy2(DATA/name,backup/name)
    changes=[]
    for split in ("train","validation"):
        records=rows(split)
        for row in records:
            cat=row["category"]; variant=int(row["id"].rsplit("-",1)[1]); family=int(row["id"].split("-")[-2])
            # Preserve original targets; replace only the overly similar held-out request wording.
            if split=="validation" and cat in ("requirements","steps"):
                action=json.loads(row["messages"][1]["content"])
                name={"passport_issuance":"إصدار الجواز السعودي","passport_renewal":"تجديد الجواز السعودي","passport_appointments":"مواعيد الجوازات"}[action["arguments"]["service"]]
                aspect="الشروط التي ينبغي الاطلاع عليها" if cat=="requirements" else "تسلسل الإجراءات"
                row["messages"][0]["content"]=(f"قبل البدء في {name}، أحتاج توضيح {aspect}." if row["dialect"]=="msa" else f"بخصوص {name}، اشرح لي "+("وش لازم أعرف قبل أبدأ." if cat=="requirements" else "وش أسوي أول وبعدين وش أسوي."))
                row["messages"][0]["content"]+=["", " أستفسر فقط.", " لن أنفذ الطلب الآن.", " أعطني التفاصيل المتوفرة.", " حسب الدليل المتاح.", " لا أحتاج موعدا.", " للاستعداد مسبقا.", " مع بيان المصدر.", " دون تقديم بيانات شخصية.", " في حدود معلوماتك الموثقة."][variant]
                changes.append({"id":row["id"],"reason":"Distinct held-out information request wording"})
            if cat=="ambiguous" and variant<4:
                cancel=variant<2
                task="إلغاء حجزي" if cancel else "الاستعلام عن حجزي"
                formal=["أحتاج {task}، ولا أعرف رقمه المرجعي.","أرغب في {task} لكن المرجع غير متوفر لدي.","هل تساعدني في {task} قبل أن أعطيك الرقم؟","أود {task}؛ نسيت المرجع.","ساعدني على {task}. سأبحث عن الرقم.","أطلب {task} ولم أرفق رقما.","أريد {task} ولكن ليس لدي مرجع الآن.","ما المطلوب مني من أجل {task} إذا لم أذكر رقمه؟","جهز {task}، وسأزودك بالمرجع لاحقا.","لدي موعد محفوظ وأحتاج {task}؛ أي معرف يلزمك لاسترجاعه؟"]
                saudi=["أبي {task} بس ناسي الرقم.","ودي {task} وما عندي المرجع.","ساعدني في {task}، الرقم أدوره بعدين.","أبغى {task} بس ما كتبت لك المرجع.","ممكن {task}؟ لحظة أجيب الرقم.","احتاج {task} والمرجع مو معي.","أبيك تساعدني في {task}، ناسي مرجعه.","وش تحتاج عشان {task}؟ ما عندي رقمه الحين.","ودي {task} وبعطيك الرقم بعد شوي.","عندي موعد مسجل وأبغى {task}؛ أي رقم تحتاج عشان توصله؟"]
                prompt=(formal if row["dialect"]=="msa" else saudi)[family].format(task=task)
                if variant%2:prompt+=" لو سمحت."
                ref=f"DEMO-{family:02}{variant:010}"
                row["messages"]=[msg("user",prompt),msg("assistant",clarify("ما الرقم المرجعي للحجز التجريبي؟")),msg("user",ref),msg("assistant",call("cancel_appointment" if cancel else "get_appointment",reference=ref))]
                row["category"]="missing_reference";row["family"]=f"missing_reference-{row['dialect']}-{family}"
                changes.append({"id":row["id"],"reason":"Teach missing-reference clarification and follow-up call"})
            # Arabic digits in a bounded subset; target arguments remain normalized ASCII.
            if cat=="list" and variant in (7,9):
                row["messages"][0]["content"]=row["messages"][0]["content"].translate(str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩"))
                changes.append({"id":row["id"],"reason":"Arabic-digit date input with normalized tool arguments"})
        write_jsonl(DATA/f"{split}.jsonl",records)
    golden=rows("golden")
    for row in golden:
        if row["category"]=="supported":
            _,kind,num=row["id"].split("-"); i=int(num); f=row["fixture"]
            row["steps"][0]["user"]=GOLD[kind][i].format(city=f["city"],date=f["date"],slot=f["slot"],ref=f["reference"])
            row["dialect"]="msa" if i%2==0 else "saudi"
            if kind=="info":row["dialect"]="saudi" if i in (0,4,7,9,10,14) else "msa"
            if kind=="list" and i in (3,10):
                row["steps"][0]["user"]=row["steps"][0]["user"].translate(str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩"))
            changes.append({"id":row["id"],"reason":"Replace repeated golden request with distinct AI-authored phrasing"})
        elif row["id"].startswith("gold-edge-") and int(row["id"].split("-")[-1])<20:
            i=int(row["id"].split("-")[-1]);prompt,question=EDGE[i]
            row["steps"][0]={"user":prompt,"expected":clarify(question)}
            changes.append({"id":row["id"],"reason":"Broaden clarification coverage before human golden review"})
    write_jsonl(DATA/"golden.jsonl",golden)
    manifest={"revision":"v2","date":"2026-12-12","author":"AI-assisted revision by Codex","human_approval":False,"prior_version_commit":"ec54d792fc48cbe57e888887a5587f03bf28dcfd","changes":changes,"hashes":{f"{s}.jsonl":hashlib.sha256((DATA/f"{s}.jsonl").read_bytes()).hexdigest() for s in ("train","validation","golden")}}
    (DATA/"revision_v2.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Revised {len({c['id'] for c in changes})} records; human approvals remain pending. V1 saved in {backup}.")

if __name__=="__main__":main()
