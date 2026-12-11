import unittest
from scripts.review_data import audit, rows, check_review
from router.schema import validate
from scripts.evaluate import macro_f1, fixture, FixedBackend, matches

class DataTests(unittest.TestCase):
    def test_split_counts_and_overlap(self): self.assertEqual(audit()["train"],1800)
    def test_all_targets_validate(self):
        for split in ("train","validation"):
            for row in rows(split):
                for message in row["messages"]:
                    if message["role"]=="assistant": validate(message["content"])
    def test_balanced_language(self):
        for split in ("train","validation"):
            records=rows(split)
            self.assertEqual(sum(r["dialect"]=="msa" for r in records),len(records)//2)
    def test_golden_categories(self):
        records=rows("golden")
        self.assertEqual(sum(r["category"]=="supported" for r in records),80)
        self.assertEqual(sum(r["category"]=="adversarial" for r in records),10)
    def test_unreviewed_data_not_approved(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        Path("runtime").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir="runtime") as directory:
            with patch("scripts.review_data.DATA",Path(directory)):
                with self.assertRaises(ValueError): check_review("train")
    def test_macro_f1_penalizes_invalid(self):
        score,_=macro_f1([("a","a"),("b","invalid")])
        self.assertEqual(score,0.5)
    def test_golden_supported_fixtures_execute(self):
        from scripts.evaluate import substitute
        for row in rows("golden"):
            if row["category"]!="supported": continue
            backend=FixedBackend(); engine=fixture(row,backend); ref=None
            for step in row["steps"]:
                step=substitute(step,ref)
                if step.get("confirm"):
                    self.assertIsNotNone(engine.pending,row["id"])
                    result=engine.confirm(engine.pending["token"])["result"]
                    self.assertEqual(result["status"],step["expected_status"])
                    ref=result["reference"]
                else:
                    backend.action=step["expected"]
                    response=engine.turn(step["user"])
                    if backend.action["name"] in ("book_appointment","cancel_appointment"):
                        self.assertTrue(response.get("pending"),row["id"])
                    else: self.assertTrue(response.get("result",{}).get("ok"),row["id"])
            engine.store.db.close()

if __name__=="__main__": unittest.main()
