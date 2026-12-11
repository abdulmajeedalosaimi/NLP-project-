from datetime import timedelta
from pathlib import Path
import streamlit as st
from router.backend import DemoBackend, LlamaBackend
from router.engine import Engine
from router.store import Store

st.set_page_config(page_title="مساعد الجوازات التجريبي", page_icon="💬", layout="centered")
st.markdown('''<style>[data-testid="stChatMessage"] {direction:rtl;text-align:right}
h1,h2,h3,p {direction:rtl} textarea {direction:rtl;text-align:right}
code,pre {direction:ltr;text-align:left;unicode-bidi:isolate}</style>''', unsafe_allow_html=True)
st.title("مساعد الجوازات التجريبي")
st.caption("مشروع تعليمي مستقل • لا يتصل بأبشر • جميع الحجوزات وهمية • لا تدخل بيانات شخصية")
mode = st.sidebar.selectbox("محرك المحادثة", ["عرض بالقواعد", "نموذج محلي عبر llama.cpp"])
url = st.sidebar.text_input("عنوان الخادم المحلي", "http://127.0.0.1:8080")
key = (mode, url)
if st.session_state.get("engine_key") != key:
    Path("runtime").mkdir(exist_ok=True)
    try:
        backend = DemoBackend() if mode.startswith("عرض") else LlamaBackend(url)
    except ValueError:
        st.error("استخدم عنوان خادم محلي مثل http://127.0.0.1:8080")
        st.stop()
    if "engine" in st.session_state:
        st.session_state.engine.store.db.close()
    st.session_state.engine = Engine(Store("runtime/demo.sqlite"), backend)
    st.session_state.engine_key = key
    st.session_state.chat = []
engine = st.session_state.engine
if mode.startswith("عرض"):
    st.warning("وضع اختبار الواجهة بالقواعد. لم يتم تحميل نموذج أو إجراء fine-tuning في هذا الوضع.")
if st.sidebar.button("إعادة ضبط جلستي التجريبية"):
    engine.reset()
    st.session_state.chat = []
    st.rerun()
day = (engine.store.today + timedelta(days=1)).isoformat()
st.sidebar.markdown(f"جرّب: أبي موعد للجوازات بالرياض بتاريخ `{day}`")
st.sidebar.markdown("أو: ما خطوات تجديد الجواز؟")
for role, item in st.session_state.chat:
    with st.chat_message(role):
        st.write(item["text"])
        if item.get("action"):
            with st.expander("استدعاء الوظيفة ونتيجتها"):
                st.json(item["action"])
                if "result" in item:
                    st.json(item["result"])
if engine.pending:
    token = engine.pending["token"]
    yes, no = st.columns(2)
    if yes.button("أؤكد العملية التجريبية", key=token):
        st.session_state.chat.append(("assistant", engine.confirm(token)))
        st.rerun()
    if no.button("تراجع", key="reject-" + token):
        st.session_state.chat.append(("assistant", engine.reject()))
        st.rerun()
if prompt := st.chat_input("اكتب طلبك بالعربية"):
    st.session_state.chat.append(("user", {"text":prompt}))
    with st.spinner("جار معالجة الطلب..."):
        result = engine.turn(prompt)
    st.session_state.chat.append(("assistant", result))
    st.rerun()
