import json
import unittest
from runner.kaggle_diagnostics import classify, diagnose, UNKNOWN

class DiagnosticsTests(unittest.TestCase):
    def test_known_exception_does_not_echo_private_prompt(self):
        logs = json.dumps([{'data':'private story SECRET_TOKEN\n'}, {'data':'RuntimeError: Offline runtime Python/platform mismatch; rebuild for the Kaggle image.\n'}])
        self.assertEqual(classify(logs), 'Offline browser pack Python/platform mismatch.')
    def test_kitten_archive(self):
        self.assertEqual(classify('studio.runtime_pack.RuntimeSetupError: KittenTTS voice pack not found in the attached dataset.'), 'KittenTTS archive files missing from attached dataset.')
    def test_unknown_never_echoed(self):
        self.assertEqual(classify('RuntimeError: a very private detail'), UNKNOWN)
        self.assertEqual(classify('    raise RuntimeError("Offline runtime Python/platform mismatch")'), UNKNOWN)
    def test_missing_log(self):
        class Api:
            def kernels_logs(self, kernel):
                raise RuntimeError('private credentials')
        self.assertEqual(diagnose(Api(), 'owner/cloud-video-abcdef123456'), 'Kaggle log unavailable; inspect the private notebook.')
