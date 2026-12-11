import json
import re
import urllib.request
from router.schema import SYSTEM, call, clarify, unsupported, normalize

class LlamaBackend:
    """Local llama-server chat endpoint. No cloud API or silent demo fallback."""
    def __init__(self, url="http://127.0.0.1:8080"):
        if not re.fullmatch(r"http://(127\.0\.0\.1|localhost):\d{1,5}", url):
            raise ValueError("Only a local inference endpoint is allowed")
        self.url = url

    def health(self):
        with urllib.request.urlopen(self.url + "/health",timeout=10) as response:
            return response.status == 200

    def predict(self, messages):
        body = {"messages": [{"role": "system", "content": SYSTEM}] + messages,
                "temperature": 0, "seed": 42, "max_tokens": 512,
                "chat_template_kwargs": {"enable_thinking": False}}
        req = urllib.request.Request(self.url + "/v1/chat/completions",
              data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as response:
            return json.load(response)["choices"][0]["message"]["content"]

class DemoBackend:
    """Small deterministic UI exercise only; NEVER use as model evaluation."""
    def predict(self, messages):
        text = normalize(next(m["content"] for m in reversed(messages) if m["role"] == "user"))
        if any(w in text for w in ("تجاهل", "النظام", "ignore", "نفذ كود")):
            return unsupported()
        reference = re.search(r"DEMO-[A-Za-z0-9]+", text)
        slot = re.search(r"S-[012]-\d{4}-\d{2}-\d{2}-\d{1,2}", text)
        if "إلغاء" in text or "الغ" in text or "ألغي" in text:
            return call("cancel_appointment", reference=reference[0]) if reference else clarify("ما الرقم المرجعي للحجز التجريبي؟")
        if reference:
            return call("get_appointment", reference=reference[0])
        if slot:
            return call("book_appointment", slot_id=slot[0])
        # Carry the whole contiguous clarification chain, not unrelated old requests.
        context = text
        cursor = len(messages) - 2
        while cursor >= 1 and messages[cursor]["role"] == "assistant":
            try:
                if json.loads(messages[cursor]["content"]).get("type") != "clarification":
                    break
                context = normalize(messages[cursor-1]["content"]) + " " + context
                cursor -= 2
            except (ValueError, AttributeError):
                break
        if any(w in context for w in ("متطلبات", "المطلوب", "شروط", "خطوات", "كيف", "وش يلزم")):
            service = "passport_renewal" if "تجديد" in context or "أجدد" in context else "passport_issuance" if "إصدار" in context or "جديد" in context else "passport_appointments" if "موعد" in context else None
            if service:
                return call("get_service_info", service=service, topic="steps" if "خطوات" in context or "كيف" in context else "requirements")
        if "موعد" in context or "مواعيد" in context:
            city = next((c for c in ("الرياض", "جدة", "الدمام") if c in context), None)
            day = re.search(r"\d{4}-\d{2}-\d{2}", context)
            if not city:
                return clarify("في أي مدينة: الرياض أم جدة أم الدمام؟")
            if not day:
                return clarify("ما التاريخ المطلوب بصيغة YYYY-MM-DD؟")
            return call("list_appointments", city=city, date=day[0])
        return unsupported()
