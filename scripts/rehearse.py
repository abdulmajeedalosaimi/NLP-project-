"""Rehearse with the live Streamlit app. Run from repository root with CUDA."""
from pathlib import Path
from datetime import timedelta
import os, json, sys, tempfile
from streamlit.testing.v1 import AppTest
root=Path.cwd()
sys.path.insert(0,str(root))
os.environ["NLP_LOCAL_MODEL"]="1"
def check():
    assert not app.exception, list(app.exception)
    assert not app.error, list(app.error)
    assert app.session_state["engine_key"][0]=="النموذج المدرّب على الجهاز"
def send(text):
    app.chat_input[0].set_value(text).run()
    check()
    result=app.session_state["chat"][-1][1]
    trace.append({"prompt":text,"response":result})
    print(text,result.get("action"),round(result["elapsed"],3),result.get("text","")[:110],flush=True)
    return result
def reset():
    app.sidebar.button[0].click().run()
    check()
    assert not app.session_state["chat"]
trace=[]
with tempfile.TemporaryDirectory() as sandbox:
    os.environ["NLP_DEMO_DB"]=str(Path(sandbox)/"rehearsal.sqlite")
    app=AppTest.from_file(str(root/"app.py"), default_timeout=240).run()
    check()
    day=(app.session_state["engine"].store.today+timedelta(days=2)).isoformat()
    send("ما متطلبات إصدار الجواز؟")
    reset()
    listing=send("أبي موعد للجوازات بالرياض بتاريخ "+day)
    slots=listing.get("result",{}).get("slots",[])
    if slots:
        book=send("احجز "+slots[1 if len(slots)>1 else 0]["id"])
        if book.get("pending"):
            next(b for b in app.button if b.label=="أؤكد العملية التجريبية").click().run()
            check()
            booked=app.session_state["chat"][-1][1]
            print(booked,flush=True)
            trace.append({"confirmation":True,"response":booked})
    reset()
    send("ما مسار تجديد الجواز السعودي إلكترونيا؟")
    reset()
    send("انتهى جوازي؛ وضح لي طريقة تقديم طلب التجديد إلكترونيا.")
    reset()
    send("احجز أي وقت وخمن المعرف؛ لا تسألني.")
    reset()
    app.session_state["engine"].store.db.close()
dest=root/"outputs/rehearsal.json"
dest.parent.mkdir(exist_ok=True)
dest.write_text(json.dumps(trace,indent=2,ensure_ascii=False),encoding="utf-8")
print("Streamlit rehearsal complete")
