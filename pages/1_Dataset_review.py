import csv
import streamlit as st
from scripts.review_data import DATA, rows
from scripts.build_data import digest

st.set_page_config(page_title="مراجعة البيانات",layout="wide")
st.title("مراجعة بيانات التدريب والاختبار")
st.info("هذه أمثلة مولدة آليا. الموافقة تعني أنك قرأت المثال وتحققت من العربية والوظيفة والمعاملات. لا توافق على أمثلة لم تراجعها.")
split=st.selectbox("مجموعة البيانات",["train","validation","golden"])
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
for message in row.get("messages",[]):
    with st.chat_message("assistant" if message["role"]=="assistant" else "user"):
        st.write(message["content"])
if "steps" in row: st.json(row)
with st.expander("السجل الكامل"):st.json(row)
with st.form("review-"+selected):
    reviewer=st.text_input("اسم المراجع الحقيقي")
    notes=st.text_area("ملاحظات أو أخطاء يجب تصحيحها")
    checked=st.checkbox("قرأت هذا المثال كاملا وتحققت من صحته")
    approved=st.form_submit_button("اعتماد هذا المثال")
    rejected=st.form_submit_button("حفظ الملاحظات دون اعتماد")
if approved or rejected:
    if not reviewer.strip() or (approved and not checked):
        st.error("أدخل اسمك وأكد المراجعة الفعلية قبل الاعتماد.")
    else:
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
