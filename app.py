import os
import threading
import time
from datetime import timedelta
from pathlib import Path
import streamlit as st
from router.backend import DemoBackend, LlamaBackend
from router.engine import Engine
from router.store import Store

st.set_page_config(page_title="مساعد الجوازات التجريبي", page_icon="💬", layout="centered")
st.markdown('''<style>
[data-testid="stChatMessage"],[data-testid="stSidebar"] {direction:rtl;text-align:right}
[data-testid="stChatMessage"] {border:1px solid #81978e33;border-radius:18px;margin:0 0 12px;padding:18px}
[data-testid="stSidebar"] [data-baseweb="input"] {direction:ltr}
h1,h2,h3,p,textarea {direction:rtl;text-align:right}
code,pre,.stJson {direction:ltr;text-align:left;unicode-bidi:isolate}
.titleline {text-align:right;color:#18816d;font-weight:700;font-size:15px}
</style><div class="titleline" dir="rtl">محاكاة تعليمية مستقلة  /  خدمات الجوازات</div>''',unsafe_allow_html=True)
st.title("مساعد الجوازات التجريبي")
st.caption("لا يتصل بأبشر. جميع الحجوزات وهمية. لا تدخل بيانات شخصية.")
st.sidebar.header("إعدادات الجلسة")
modes=["عرض بالقواعد", "نموذج محلي عبر llama.cpp", "النموذج المدرّب على الجهاز"]
modes.append("نموذج التسليم المحلي من Hugging Face")
default_mode={"1": 2, "adapter": 3}.get(os.getenv("NLP_LOCAL_MODEL"), 0)
mode=st.sidebar.selectbox("محرك المحادثة",modes,index=default_mode)
url=st.sidebar.text_input("عنوان الخادم المحلي","http://127.0.0.1:8080") if mode==modes[1] else ""
@st.cache_resource(show_spinner="جارٍ تحميل نموذج الجوازات على الجهاز…")
def local_backend(use_adapter=False):
    if use_adapter:
        from router.hub_adapter import HubAdapter
        model=HubAdapter()
    else:
        from router.qwen_local import Qwen
        model=Qwen("models/fine-tuned-Q4_K_M.gguf")
    lock=threading.Lock()
    class LockedModel:
        def predict(self,messages):
            with lock: return model.predict(messages)
    return LockedModel()
key = (mode, url)
if st.session_state.get("engine_key") != key:
    Path("runtime").mkdir(exist_ok=True)
    try:
        if mode in modes[2:]:
            backend = local_backend(mode == modes[3])
        else:
            backend = DemoBackend() if mode == modes[0] else LlamaBackend(url)
    except (ImportError, OSError, RuntimeError) as err:
        hint = "تحقق من تثبيت متطلبات النموذج واتصال الإنترنت للتنزيل الأول." if mode == modes[3] else "تحقق من الملفات وإصدار CUDA."
        st.error(f"تعذر تحميل النموذج المحلي. {hint} ({type(err).__name__})")
        st.stop()
    except ValueError:
        st.error("استخدم عنوان خادم محلي مثل http://127.0.0.1:8080" if mode==modes[1] else "تحقق من ملفات النموذج وإصدارات المكتبات.")
        st.stop()
    if "engine" in st.session_state:
        st.session_state.engine.store.db.close()
    st.session_state.engine = Engine(Store(os.environ.get("NLP_DEMO_DB", "runtime/demo.sqlite")), backend)
    st.session_state.engine_key = key
    st.session_state.chat = []
engine = st.session_state.engine
if mode.startswith("عرض"):
    st.warning("وضع اختبار الواجهة بالقواعد. لم يتم تحميل نموذج أو إجراء fine-tuning في هذا الوضع.")
elif mode==modes[3]:
    st.sidebar.success("نموذج التسليم متصل محليًا • Qwen3 + LoRA")
    st.sidebar.caption("تخص نتائج التقرير نسخة GGUF المضغوطة. قد تختلف قرارات هذه النسخة.")
elif mode==modes[2]:
    st.sidebar.success("النموذج المدرّب متصل محليًا • Qwen3")
if st.sidebar.button("إعادة ضبط جلستي التجريبية"):
    engine.reset()
    st.session_state.chat = []
    st.rerun()
day = (engine.store.today + timedelta(days=1)).isoformat()
st.sidebar.markdown(f"جرّب: أبي موعد للجوازات بالرياض بتاريخ `{day}`")
st.sidebar.markdown("أو: ما خطوات تجديد الجواز؟")
if not st.session_state.chat:
    st.subheader("وش تحتاج اليوم؟")
    st.write("أقدر أوضّح لك خطوات إصدار الجواز أو تجديده، وأعرض مواعيد تجريبية في الرياض وجدة والدمام.")
    st.caption("الحجز والإلغاء يحتاجان تأكيدك. تقدر تتراجع قبل التنفيذ.")
for role, item in st.session_state.chat:
    with st.chat_message(role):
        st.write(item["text"])
        if "elapsed" in item:
            st.caption(f"زمن الرد {item['elapsed']:.2f} ثانية")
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
        started=time.perf_counter()
        result = engine.turn(prompt)
        result["elapsed"]=time.perf_counter()-started
    st.session_state.chat.append(("assistant", result))
    st.rerun()
