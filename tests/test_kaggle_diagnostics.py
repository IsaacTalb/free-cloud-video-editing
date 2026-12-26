import json
import unittest
from runner.kaggle_diagnostics import classify, diagnose, inspect_dataset, UNKNOWN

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

    def test_metadata_only(self):
        from types import SimpleNamespace
        class Api:
            def dataset_list_files(self, ref, **kwargs):
                return SimpleNamespace(error_message='', next_page_token='', files=[SimpleNamespace(name='folder/studio-runtime.tar.gz'),SimpleNamespace(name='secret-name'),SimpleNamespace(name='studio-runtime.tar.gz.sha256')])
        result=inspect_dataset(Api(),'owner/dataset','studio-runtime.tar.gz','Browser dataset')
        self.assertIn('archive at root=False, checksum at root=True, nested archive=True',result)
        self.assertNotIn('secret-name',result)

    def test_media_manifest_and_audio_errors(self):
        for error, outcome in [
            ('studio.runtime_pack.RuntimeSetupError: Optional media dataset lacks studio-media.json at its root.', 'Optional media dataset is missing its root studio-media.json manifest.'),
            ('ValueError: Private media checksum mismatch', 'Private media file checksum does not match its manifest.'),
            ('RuntimeError: Final MP4 failed technical QA', 'Final MP4 failed audio/video technical quality checks.'),
            ('playwright._impl._errors.Error: Page.evaluate: private detail', 'Browser animation failed during rendering.'),
        ]:
            self.assertEqual(classify('WARNING: failed to resolve unrelated host\n'+error), outcome)

    def test_unknown_traceback_has_safe_stage_only(self):
        logs = 'File "/tmp/private/studio/audio/pacing.py", line 21, in fn\nRuntimeError: my secret'
        self.assertEqual(classify(logs), 'Kaggle error during narration pacing; inspect private CLI logs.')

    def test_media_metadata_only(self):
        from runner.kaggle_diagnostics import inspect_media_dataset
        from types import SimpleNamespace
        class Api:
            def dataset_list_files(self, ref, **kwargs):
                return SimpleNamespace(error_message='', next_page_token='', files=[SimpleNamespace(name='folder/studio-media.json'),SimpleNamespace(name='secret-name')])
        result = inspect_media_dataset(Api(), 'owner/dataset')
        self.assertIn('manifest at root=False, nested=True', result)
        self.assertNotIn('secret-name', result)
