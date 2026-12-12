import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.build_data import DATA
from scripts.experimental_review import check_experimental

class ExperimentalReviewTests(unittest.TestCase):
    def test_current_experiment_preserves_human_ledger(self):
        before=(DATA/'reviews.csv').read_bytes()
        self.assertEqual(check_experimental()['review_mode'],'ai_reviewed_experimental')
        self.assertEqual(before,(DATA/'reviews.csv').read_bytes())

    def test_changed_data_and_failed_review_are_rejected(self):
        with tempfile.TemporaryDirectory(dir='runtime') as directory:
            target=Path(directory)
            for name in ('train.jsonl','validation.jsonl','golden.jsonl','ai_review.json','pretraining_audit.json','experimental.freeze.json'):
                shutil.copy2(DATA/name,target/name)
            with patch('scripts.experimental_review.DATA',target),patch('scripts.review_data.DATA',target):
                check_experimental()
                path=target/'golden.jsonl'; original=path.read_bytes()
                path.write_bytes(original+b'\n')
                with self.assertRaisesRegex(ValueError,'stale'):check_experimental()
                path.write_bytes(original)
                report_path=target/'ai_review.json';report=json.loads(report_path.read_text(encoding='utf-8'))
                report['records'][0]['findings']=['Unresolved issue']
                report_path.write_text(json.dumps(report),encoding='utf-8')
                with self.assertRaisesRegex(ValueError,'Missing or changed'):check_experimental()

if __name__=='__main__':unittest.main()
