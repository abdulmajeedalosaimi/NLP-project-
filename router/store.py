import json
import sqlite3
import uuid
from datetime import date, timedelta
from pathlib import Path
from router.schema import CITIES, validate

ROOT = Path(__file__).resolve().parents[1]

class Store:
    def __init__(self, path=":memory:", today=None, reference_factory=None):
        self.today = today or date.today()
        self.reference_factory = reference_factory or (lambda: "DEMO-" + uuid.uuid4().hex[:12].upper())
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS slots(id TEXT PRIMARY KEY,city TEXT,day TEXT,time TEXT);
        CREATE TABLE IF NOT EXISTS bookings(reference TEXT PRIMARY KEY,slot_id TEXT,owner TEXT,status TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS active_slot ON bookings(slot_id) WHERE status='active';
        """)
        self.seed()

    def seed(self):
        with self.db:
            for n in range(1, 15):
                day = (self.today + timedelta(days=n)).isoformat()
                for ci, city in enumerate(CITIES):
                    for hour in (9, 11, 14):
                        sid = f"S-{ci}-{day}-{hour}"
                        self.db.execute("INSERT OR IGNORE INTO slots VALUES(?,?,?,?)", (sid, city, day, f"{hour:02}:00"))

    def reset(self, owner):
        with self.db:
            self.db.execute("DELETE FROM bookings WHERE owner=?", (owner,))

    def execute(self, action, owner, *, confirmed=False):
        action = validate(action)
        if action["type"] != "tool_call":
            raise ValueError("Not a function call")
        name, args = action["name"], action["arguments"]
        if name in ("book_appointment", "cancel_appointment") and not confirmed:
            return {"ok": False, "error": "confirmation_required"}
        if name == "get_service_info":
            cards = json.loads((ROOT / "data/service_cards.json").read_text(encoding="utf-8"))
            card = cards[args["service"]]
            return {"ok": True, "text": card[args["topic"]], "source": card["source"], "review_status": card["review_status"]}
        if name == "list_appointments":
            if date.fromisoformat(args["date"]) <= self.today:
                return {"ok": False, "error": "past_date"}
            rows = self.db.execute("""SELECT * FROM slots WHERE city=? AND day=? AND id NOT IN
                (SELECT slot_id FROM bookings WHERE status='active') ORDER BY time""", (args["city"], args["date"])).fetchall()
            return {"ok": True, "slots": [dict(r) for r in rows]}
        if name == "book_appointment":
            slot = self.db.execute("SELECT * FROM slots WHERE id=?", (args["slot_id"],)).fetchone()
            if not slot or date.fromisoformat(slot["day"]) <= self.today:
                return {"ok": False, "error": "unavailable_slot"}
            reference = self.reference_factory()
            try:
                with self.db:
                    self.db.execute("INSERT INTO bookings VALUES(?,?,?,'active')", (reference, args["slot_id"], owner))
            except sqlite3.IntegrityError:
                return {"ok": False, "error": "unavailable_slot"}
            return {"ok": True, "reference": reference, "status": "active", "slot": dict(slot)}
        row = self.db.execute("""SELECT b.*,s.city,s.day,s.time FROM bookings b JOIN slots s ON b.slot_id=s.id
            WHERE reference=? AND owner=?""", (args["reference"], owner)).fetchone()
        if not row:
            return {"ok": False, "error": "unknown_reference"}
        if name == "cancel_appointment":
            if row["status"] == "cancelled":
                return {"ok": False, "error": "already_cancelled"}
            with self.db:
                self.db.execute("UPDATE bookings SET status='cancelled' WHERE reference=? AND owner=?", (args["reference"], owner))
            return {"ok": True, "reference": args["reference"], "status": "cancelled"}
        result = dict(row)
        result.pop("owner")
        return {"ok": True, "booking": result}

ERRORS = {
    "confirmation_required": "تحتاج العملية إلى تأكيد صريح.",
    "past_date": "اختر تاريخا مستقبليا بصيغة YYYY-MM-DD.",
    "unavailable_slot": "هذا الموعد غير متاح. اطلب قائمة جديدة.",
    "unknown_reference": "لم أجد هذا المرجع في حجوزات جلستك التجريبية.",
    "already_cancelled": "هذا الحجز ملغى بالفعل.",
}

def render_result(result):
    """Deterministic Arabic rendering prevents fabricated operational outcomes."""
    if not result["ok"]:
        return ERRORS.get(result["error"], "تعذر تنفيذ الطلب التجريبي.")
    if "text" in result:
        return result["text"] + "\n\nالمصدر: " + result["source"]
    if "slots" in result:
        if not result["slots"]:
            return "لا توجد مواعيد تجريبية متاحة لهذا اليوم. تتوفر بيانات للأيام الأربعة عشر القادمة فقط."
        return "المواعيد التجريبية المتاحة:\n" + "\n".join(f"- {s['city']}، `{s['day']}`، `{s['time']}` — `{s['id']}`" for s in result["slots"])
    if "booking" in result:
        b = result["booking"]
        status = "نشط" if b["status"] == "active" else "ملغى"
        return f"الحجز التجريبي `{b['reference']}`: {b['city']}، `{b['day']}`، `{b['time']}`، الحالة: {status}."
    if result["status"] == "cancelled":
        return f"تم إلغاء الحجز التجريبي `{result['reference']}`."
    s = result["slot"]
    return f"تم الحجز التجريبي في {s['city']} بتاريخ `{s['day']}` الساعة `{s['time']}`. المرجع: `{result['reference']}`."
