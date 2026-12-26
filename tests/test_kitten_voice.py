import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import numpy as np
from studio.kitten_voice import KittenSpeech, MODEL_ID, select_voice
from runner import bridge


class KittenTests(unittest.TestCase):
    def test_selector(self):
        self.assertEqual(select_voice("[voice:female] A book."), ("Grace", "A book."))
        self.assertEqual(select_voice("[voice:male]\nA book."), ("Danny", "A book."))
        self.assertEqual(select_voice("A book.", "Max"), ("Max", "A book."))
        with self.assertRaises(ValueError):
            select_voice("[voice:unknown] A book.")

    def test_voice_metadata_and_non_silent_output(self):
        model = Mock(sample_rate=24000, available_voices={"en":["Danny","Grace"]})
        model.generate.return_value = np.ones(24000, dtype=np.float32)*.1
        tts = KittenSpeech("", "female", model=model)
        self.assertEqual(tts.metadata["model"], MODEL_ID)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice.wav"
            self.assertEqual(tts.synthesize("Original fixture.", path), 1)
            self.assertTrue(path.is_file())
        model.generate.assert_called_once_with("Original fixture.", voice="Grace", language="en")

    def test_kernel_attaches_both_private_datasets_without_internet_or_secrets(self):
        job={"id":"abcdef123456","style":"blocky","kind":"script","prompt":"A robot walks.","profile":{}}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "KAGGLE_RUNTIME_DATASET":"owner/browser",
            "KAGGLE_INSTALL_BROWSER":"true",
            "GEMINI_API_KEY":"NEVER_IN_NOTEBOOK",
        }):
            folder=Path(tmp)
            bridge.make_kernel(job,folder,"owner",kitten_dataset="owner/kitten",kitten_voice="Grace")
            meta=json.loads((folder/"kernel-metadata.json").read_text())
            self.assertEqual(meta["dataset_sources"],["owner/browser","owner/kitten"])
            self.assertFalse(meta["enable_internet"])
            self.assertTrue(meta["is_private"])
            source=(folder/"render.py").read_text()
            compile(source,"render.py","exec")
            self.assertIn("find_voice_pack('owner/kitten')",source)
            self.assertIn("'Grace'",source)
            self.assertNotIn("NEVER_IN_NOTEBOOK",source)
            self.assertIn("kitten_voice=KITTEN",source)

    def test_live_workflow_has_no_gemini_or_network_voice_settings(self):
        workflow=(bridge.ROOT/".github/workflows/render.yml").read_text()
        self.assertNotIn("GEMINI_API_KEY",workflow)
        self.assertNotIn("ENABLE_GEMINI_TTS",workflow)
        self.assertNotIn("ENABLE_NETWORK_TTS",workflow)
        self.assertIn("KAGGLE_KITTEN_DATASET",workflow)
        self.assertIn("KITTEN_TTS_VOICE",workflow)
