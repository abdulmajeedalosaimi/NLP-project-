import copy
import json
import unittest
from scripts.review_all_data import replay_training, replay_golden
from scripts.review_data import rows


class ReviewReplayTests(unittest.TestCase):
    def test_every_record_replays(self):
        for split in ('train','validation','golden'):
            for row in rows(split):
                findings=replay_golden(row) if split=='golden' else replay_training(row)
                self.assertEqual(findings,[],row['id'])

    def test_booking_result_without_confirmation_is_detected(self):
        row=copy.deepcopy(next(r for r in rows('train') if r['category']=='book'))
        row['messages']=[m for m in row['messages'] if not m['content'].startswith('تم تأكيد العملية')]
        self.assertTrue(replay_training(row))

    def test_incorrect_tool_result_is_detected(self):
        row=copy.deepcopy(next(r for r in rows('train') if r['category']=='list'))
        row['messages'][2]['content']='نتيجة أداة موثوقة من التطبيق: '+json.dumps({'ok':True,'slots':[]})
        self.assertTrue(replay_training(row))

    def test_wrong_city_is_detected(self):
        row=copy.deepcopy(next(r for r in rows('train') if r['category']=='list'))
        action=json.loads(row['messages'][1]['content']);action['arguments']['city']='جدة'
        row['messages'][1]['content']=json.dumps(action)
        self.assertTrue(replay_training(row))

if __name__=='__main__':unittest.main()
