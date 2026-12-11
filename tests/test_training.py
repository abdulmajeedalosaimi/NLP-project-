import json
import unittest
from pathlib import Path
from scripts.train import tokenize_records

class ToyTokenizer:
    eos_token="<eos>"
    def apply_chat_template(self,messages,**kwargs):
        assert kwargs["enable_thinking"] is False
        return f"PROMPT WITH {len(messages)} MESSAGES: ASSISTANT:"
    def encode(self,text,**kwargs): return list(text.encode("utf-8"))

class TrainingTests(unittest.TestCase):
    def test_only_assistant_targets_have_loss(self):
        records=[{"id":"test","messages":[{"role":"user","content":"hello"},{"role":"assistant","content":"one"},{"role":"user","content":"again"},{"role":"assistant","content":"two"}]}]
        examples=tokenize_records(records,ToyTokenizer())
        self.assertEqual(len(examples),2)
        for row,target in zip(examples,("one<eos>","two<eos>")):
            labels=[n for n in row["labels"] if n!=-100]
            self.assertEqual(bytes(labels).decode(),target)
            self.assertLessEqual(len(row["input_ids"]),2048)
            self.assertEqual(len(row["labels"]),len(row["input_ids"]))
    def test_notebook_cells_are_syntax_valid(self):
        notebook=json.loads(Path("notebooks/train_colab.ipynb").read_text(encoding="utf-8"))
        for cell in notebook["cells"]:
            if cell["cell_type"]=="code": compile("".join(cell["source"]),"notebook","exec")
    def test_oversized_context_is_not_silently_truncated(self):
        class LongTokenizer(ToyTokenizer):
            def apply_chat_template(self,messages,**kwargs):return "x"*2048
        with self.assertRaisesRegex(ValueError,"Context exceeds"):
            tokenize_records([{"id":"too-long","messages":[{"role":"user","content":"hi"},{"role":"assistant","content":"ok"}]}],LongTokenizer())

if __name__=="__main__": unittest.main()
