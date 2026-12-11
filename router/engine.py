import json
import re
import uuid
from router.schema import validate, normalize
from router.store import render_result

class Engine:
    def __init__(self, store, backend, owner=None):
        self.store, self.backend = store, backend
        self.owner = owner or uuid.uuid4().hex
        self.messages = []
        self.user_inputs = []
        self.pending = None
        self.offered_slots = set()

    def reset(self):
        self.store.reset(self.owner)
        self.messages.clear()
        self.user_inputs.clear()
        self.pending = None
        self.offered_slots.clear()

    def turn(self, text):
        # Any new message supersedes the pending proposal. Confirmation is a UI event.
        self.pending = None
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            return {"text": "أدخل طلبا واضحا لا يتجاوز ٤٠٠٠ حرف.", "error": "input_length"}
        self.messages.append({"role": "user", "content": text})
        self.user_inputs.append(text)
        try:
            raw = self.backend.predict(self.messages[-24:])
            action = validate(raw)
        except Exception as exc:
            self.messages.append({"role": "assistant", "content": json.dumps({"type":"clarification", "message":"أعد صياغة الطلب من فضلك."}, ensure_ascii=False)})
            return {"text": "تعذر فهم مخرجات النموذج أو الاتصال به. أعد المحاولة.", "error": type(exc).__name__}
        self.messages.append({"role": "assistant", "content": json.dumps(action, ensure_ascii=False)})
        if action["type"] != "tool_call":
            # Free-form model answers may falsely claim an operation; only tools render outcomes.
            if action["type"] == "answer":
                return {"text": "يرجى تحديد الخدمة أو الطلب لأسترجع النتيجة من الأداة.", "action": action}
            return {"text": action["message"], "action": action}
        name, args = action["name"], action["arguments"]
        users = "\n".join(normalize(m) for m in self.user_inputs)
        if name == "list_appointments" and args["date"] not in users:
            return {"text": "حدد التاريخ صراحة بصيغة YYYY-MM-DD.", "action": action, "error": "ungrounded_date"}
        if "reference" in args and args["reference"] not in re.findall(r"DEMO-[A-Za-z0-9]+", users):
            return {"text": "اكتب الرقم المرجعي للحجز التجريبي صراحة.", "action": action, "error": "ungrounded_reference"}
        if name == "book_appointment":
            if args["slot_id"] not in self.offered_slots or args["slot_id"] not in users:
                return {"text": "اختر معرفا من قائمة المواعيد المعروضة واكتبه في المحادثة.", "action": action, "error": "ungrounded_slot"}
        if name in ("book_appointment", "cancel_appointment"):
            self.pending = {"token": uuid.uuid4().hex, "action": action}
            verb = "حجز الموعد" if name == "book_appointment" else "إلغاء الحجز"
            return {"text": f"هل تؤكد {verb} التجريبي: {next(iter(args.values()))}؟ استخدم زر التأكيد.", "action": action, "pending": True}
        return self._execute(action)

    def _execute(self, action, confirmed=False):
        result = self.store.execute(action, self.owner, confirmed=confirmed)
        if "slots" in result:
            self.offered_slots = {s["id"] for s in result["slots"]}
        self.messages.append({"role": "user", "content": "نتيجة أداة موثوقة من التطبيق: " + json.dumps(result, ensure_ascii=False)})
        text = render_result(result)
        self.messages.append({"role": "assistant", "content": json.dumps({"type":"answer", "message":text}, ensure_ascii=False)})
        return {"text": text, "action": action, "result": result}

    def confirm(self, token):
        if not self.pending or self.pending["token"] != token:
            return {"text": "لا يوجد طلب صالح للتأكيد أو تم تنفيذه بالفعل.", "error": "stale_confirmation"}
        action = self.pending["action"]
        self.pending = None  # Consume before execution; duplicate clicks cannot repeat a write.
        return self._execute(action, confirmed=True)

    def reject(self):
        self.pending = None
        return {"text": "تم التراجع عن العملية؛ لم يتغير الحجز."}
