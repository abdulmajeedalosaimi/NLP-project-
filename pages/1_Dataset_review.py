import csv
import streamlit as st
from scripts.review_data import DATA, rows, review_status
from scripts.build_data import digest
from router.schema import DESCRIPTIONS
import json

st.set_page_config(page_title="مراجعة البيانات",layout="wide")
st.title("مراجعة بيانات التدريب والاختبار")
if (DATA/"experimental.freeze.json").exists():
    st.info("تم اختيار مسار تدريب تجريبي ببيانات مراجعة آليا. الموافقات البشرية أدناه محفوظة بشكل مستقل؛ لا يعني ذلك اكتمال المراجعة البشرية. نسخة البيانات التجريبية مجمدة.")
st.info("هذه أمثلة مولدة آليا. الموافقة تعني أنك قرأت المثال وتحققت من العربية والوظيفة والمعاملات. لا توافق على أمثلة لم تراجعها.")
status=review_status()
for column,group in zip(st.columns(3),("golden","validation","train")):
    column.metric(group,f"{status[group]['approved']} / {status[group]['total']}")
with st.expander("طريقة المراجعة — ابدأ بالاختبار الذهبي",expanded=True):
    st.markdown("""1. اقرأ طلب المستخدم وسياق المحادثة بالكامل.
2. تحقق أن الوظيفة والمعاملات تعكس الطلب، وأن المدينة والتاريخ والمعرف لم تُخترع.
3. عند نقص معلومة، يجب أن يطلب المساعد توضيحها. الحجز والإلغاء ينتظران تأكيدا مستقلا.
4. اقرأ جواب الأداة وتأكد أن الرد العربي لا يدعي نتيجة مختلفة. المواعيد والبيانات وهمية.
5. إذا وجدت مشكلة، احفظ ملاحظة دون اعتماد واذكر معرف المثال. الاختبار يستخدم تاريخا مرجعيا ثابتا هو 2026-12-08، وليس تاريخ اليوم.

مراجعة الذكاء الاصطناعي والفحوص الآلية لا تُحسب موافقة بشرية. بعد إكمال المراجعات، سنجمد الاختبار ونرفع السجل إلى GitHub قبل التدريب.""")
reviewer=st.text_input("اسم المراجع الحقيقي",key="human_reviewer")
split=st.selectbox("مجموعة البيانات",["golden","validation","train"])
records=rows(split)
ledger_path=DATA/"reviews.csv"
with ledger_path.open(encoding="utf-8-sig",newline="") as f:
    ledger=list(csv.DictReader(f))
lookup={r["id"]:r for r in ledger}
valid=lambda row: lookup.get(row["id"],{}).get("approved")=="yes" and lookup[row["id"]]["sha256"]==digest(row)
st.caption(f"الموافق عليها: {sum(valid(row) for row in records)} / {len(records)}")
pending_only=st.checkbox("عرض الأمثلة غير المعتمدة فقط",True)
choices=[r for r in records if not pending_only or not valid(r)]
if not choices:
    st.success("تمت مراجعة هذه المجموعة."); st.stop()
selected=st.selectbox("المثال",[r["id"] for r in choices])
row=next(r for r in choices if r["id"]==selected)
ai_report=DATA/"ai_review.json"
if ai_report.exists():
    checks=json.loads(ai_report.read_text(encoding="utf-8"))
    checked_row=next((r for r in checks.get("records",[]) if r["id"]==selected and r["split"]==split),None)
    if checked_row and checked_row["sha256"]==digest(row):
        if checked_row["replay_status"]=="pass":
            st.info("اجتاز هذا الإصدار فحص سير المحادثة ونتائج الأدوات آليا. هذا الفحص لا يمثل موافقة بشرية ولا نتيجة نموذج مدرب.")
        else:st.warning("ملاحظات الفحص الآلي: "+"؛ ".join(checked_row["findings"]))
    else:st.caption("تغير المثال أو لم يفحص آليا بعد؛ يحتاج إعادة الفحص.")
def show_action(action):
    if action.get("type")=="tool_call":
        st.write("**الوظيفة المتوقعة:** "+action["name"]+" — "+DESCRIPTIONS[action["name"]])
        st.json(action["arguments"])
    else:
        st.write("**نوع الرد:** "+action.get("type",""))
        st.write(action.get("message",""))

st.caption("معرف المثال: "+selected)
for message in row.get("messages",[]):
    with st.chat_message("assistant" if message["role"]=="assistant" else "user"):
        if message["role"]=="assistant":show_action(json.loads(message["content"]))
        else:st.write(message["content"])
if "steps" in row:
    if "fixture" in row:
        st.write("**سياق الاختبار الوهمي:** قد يوجد حجز سابق أو قائمة مواعيد معروضة حسب هذه البيانات.")
        st.json(row["fixture"])
    for step in row["steps"]:
        if "user" in step:
            with st.chat_message("user"):st.write(step["user"])
            with st.chat_message("assistant"):show_action(step["expected"])
        elif step.get("confirm"):
            st.write("**حدث مستقل:** يضغط المستخدم زر التأكيد. الحالة المتوقعة: "+step["expected_status"])
    st.caption("{booking_reference} يستبدل تلقائيا بالمرجع الناتج عن الحجز في الخطوة السابقة.")
with st.expander("السجل الكامل"):st.json(row)
with st.form("review-"+selected):
    notes=st.text_area("ملاحظات أو أخطاء يجب تصحيحها")
    checked=st.checkbox("قرأت هذا المثال كاملا وتحققت من صحته")
    approved=st.form_submit_button("اعتماد هذا المثال")
    rejected=st.form_submit_button("حفظ الملاحظات دون اعتماد")
if approved or rejected:
    if not reviewer.strip() or (approved and not checked):
        st.error("أدخل اسمك وأكد المراجعة الفعلية قبل الاعتماد.")
    else:
        fresh=next(r for r in rows(split) if r["id"]==selected)
        if digest(fresh)!=digest(row):
            st.error("تغير المثال أثناء المراجعة. أعد تحميل الصفحة واقرأ النسخة الجديدة.");st.stop()
        # Re-read the ledger so another page rerun does not overwrite newer reviews.
        with ledger_path.open(encoding="utf-8-sig",newline="") as f: current=list(csv.DictReader(f))
        for item in current:
            if item["id"]==selected:
                item.update(sha256=digest(row),reviewer=reviewer.strip(),approved="yes" if approved else "no",notes=notes)
        temporary=ledger_path.with_suffix(".csv.tmp")
        with temporary.open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=["id","split","sha256","reviewer","approved","notes"])
            writer.writeheader();writer.writerows(current)
        temporary.replace(ledger_path)
        st.rerun()
