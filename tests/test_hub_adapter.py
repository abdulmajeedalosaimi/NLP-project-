"""Offline checks for the public adapter entry point. No weight downloads."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

from router import hub_adapter as hub

class HubAdapterTests(unittest.TestCase):
    def test_artifacts_are_verified(self):
        with tempfile.TemporaryDirectory() as d:
            model = Path(d) / "adapter_model.safetensors"
            model.write_bytes(b"fixture")
            expected = {model.name: hashlib.sha256(b"fixture").hexdigest()}
            cache = MagicMock()
            cache.snapshot_download.return_value = d
            with patch.dict("sys.modules", {"huggingface_hub": cache}), patch.object(hub, "EXPECTED", expected):
                self.assertEqual(hub.release_files(), Path(d))
                model.write_bytes(b"bad")
                with self.assertRaises(RuntimeError):
                    hub.release_files()

    def test_uses_arabic_system_and_decodes_only_the_completion(self):
        runner = hub.HubAdapter.__new__(hub.HubAdapter)
        runner.device = "cpu"
        runner.model = MagicMock()
        runner.tokenizer = MagicMock()
        inputs = MagicMock()
        inputs.shape = (1, 15)
        runner.tokenizer.return_value.to.return_value = {"input_ids": inputs}
        message = {"role": "user", "content": "ما خطوات تجديد الجواز؟"}
        with patch.dict("sys.modules", {"torch": MagicMock()}):
            runner.predict([message])
        runner.tokenizer.apply_chat_template.assert_called_once_with(
            [{"role": "system", "content": hub.SYSTEM}, message],
            tokenize=False, add_generation_prompt=True, enable_thinking=False,
        )
        self.assertFalse(runner.model.generate.call_args.kwargs["do_sample"])
        runner.model.generate.return_value.__getitem__.assert_called_once_with((0, slice(15, None, None)))

    def test_rejects_overlong_input(self):
        runner = hub.HubAdapter.__new__(hub.HubAdapter)
        runner.device = "cpu"
        runner.tokenizer = MagicMock()
        runner.tokenizer.return_value.to.return_value["input_ids"].shape = (1, 4000)
        with patch.dict("sys.modules", {"torch": MagicMock()}), self.assertRaises(ValueError):
            runner.predict([])
