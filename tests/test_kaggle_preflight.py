import json
import tempfile
import unittest
from pathlib import Path
from runner.kaggle_preflight import make_probe,safe_report
from studio.runtime_probe import analyze_browser_error

class PreflightTests(unittest.TestCase):
    def test_private_offline_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            self.assertEqual(make_probe(folder,'owner','owner/browser','owner/voice'),'owner/cloud-video-runtime-diagnostic')
            meta=json.loads((folder/'kernel-metadata.json').read_text())
            self.assertTrue(meta['is_private']);self.assertFalse(meta['enable_gpu']);self.assertFalse(meta['enable_internet'])
            self.assertEqual(meta['dataset_sources'],['owner/browser','owner/voice'])
            compile((folder/'probe.py').read_text(),'probe.py','exec')
    def test_report_sanitizes(self):
        report=safe_report({'browser':'private script','os_id':'token with whitespace','missing_libraries':['libatk-1.0.so.0','private data']})
        self.assertEqual(report['browser'],'unknown');self.assertEqual(report['os_id'],'unknown')
        self.assertEqual(report['missing_libraries'],['libatk-1.0.so.0'])
        self.assertEqual(analyze_browser_error(RuntimeError('Host system is missing dependencies')),'missing_libraries')
