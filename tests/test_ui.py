import importlib.util
import unittest
from datetime import date
from unittest.mock import patch
from router.store import Store

@unittest.skipUnless(importlib.util.find_spec("streamlit"),"Install UI requirements to run Streamlit tests")
class UITests(unittest.TestCase):
    def test_chat_booking_confirm_cancel_reset(self):
        from streamlit.testing.v1 import AppTest
        with patch("router.store.Store",side_effect=lambda *a,**k:Store(today=date(2026,12,8))):
            app=AppTest.from_file("app.py",default_timeout=20).run()
            self.assertFalse(app.exception)
            self.assertTrue(app.warning)
            app.chat_input[0].set_value("أبي موعد للجوازات بالرياض").run()
            self.assertFalse(app.exception)
            app.chat_input[0].set_value("2026-12-09").run()
            engine=app.session_state["engine"]
            self.assertTrue(engine.offered_slots)
            slot=sorted(engine.offered_slots)[0]
            app.chat_input[0].set_value("احجز "+slot).run()
            self.assertIsNotNone(engine.pending)
            self.assertEqual(engine.store.db.execute("SELECT count(*) FROM bookings").fetchone()[0],0)
            next(b for b in app.button if b.label=="أؤكد العملية التجريبية").click().run()
            self.assertFalse(app.exception)
            ref=engine.store.db.execute("SELECT reference FROM bookings").fetchone()[0]
            app.chat_input[0].set_value("ألغي "+ref).run()
            next(b for b in app.button if b.label=="أؤكد العملية التجريبية").click().run()
            self.assertEqual(engine.store.db.execute("SELECT status FROM bookings").fetchone()[0],"cancelled")
            next(b for b in app.button if b.label=="إعادة ضبط جلستي التجريبية").click().run()
            self.assertEqual(len(app.session_state["chat"]),0)
            self.assertFalse(app.exception)
            engine.store.db.close()
    def test_review_page_does_not_auto_approve(self):
        from streamlit.testing.v1 import AppTest
        from scripts.review_data import DATA
        before=(DATA/"reviews.csv").read_bytes()
        app=AppTest.from_file("pages/1_Dataset_review.py",default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertEqual((DATA/"reviews.csv").read_bytes(),before)

if __name__=="__main__": unittest.main()
