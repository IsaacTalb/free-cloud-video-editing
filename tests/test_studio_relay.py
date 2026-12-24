"""Offline integration tests for the real package boundary. No provider calls."""
import base64
import gzip
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from runner import bridge
from runner.gemini_voice import VoiceError
from studio.director import direct_job
from studio.pipeline import render_studio_job

JOB = {"id": "abcdef123456", "style": "blocky", "kind": "script",
       "prompt": "A student walks through the door. He sets a book on the desk.",
       "profile": {}}


class PackageTests(unittest.TestCase):
    def test_empty_repository_variables_use_studio_draft(self):
        with patch.dict(os.environ, {"RENDER_ENGINE": "", "RENDER_QUALITY": ""}):
            self.assertEqual(bridge.rendering_options(), ("studio", "draft"))
        with patch.dict(os.environ, {"RENDER_ENGINE": "mistake"}):
            with self.assertRaises(bridge.StageFailure):
                bridge.rendering_options()

    def test_reproducible_code_only_tar(self):
        a = bridge.build_studio_bundle()
        b = bridge.build_studio_bundle()
        self.assertEqual(a["sha256"], b["sha256"])
        with tarfile.open(fileobj=io.BytesIO(a["tar_gz"]), mode="r:gz") as f:
            names = f.getnames()
            self.assertIn("renderer.py", names)
            self.assertIn("studio/bootstrap.py", names)
            self.assertIn("runner/gemini_voice.py", names)
            self.assertIn("studio/web/vendor/three.module.min.js", names)
            self.assertFalse(any(x.endswith((".wav", ".mp4", ".env", ".pyc")) for x in names))

    def test_private_kernel_payload_roundtrip_and_browser_optin(self):
        plan = direct_job(JOB)
        voice = {"model": "gemini-3.8-flash-tts", "voice": "Charon", "verified": True,
                 "tracks": [{"shot_id": s["id"], "text": s["narration"], "mp3": base64.b64encode(b"fixture").decode()}
                            for s in plan["shots"]]}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"KAGGLE_INSTALL_BROWSER": "true", "RENDER_QUALITY": ""}):
            folder = Path(tmp)
            bridge.make_kernel(JOB, folder, "test-owner", shot_plan=plan, voice_bundle=voice)
            src = (folder / "render.py").read_text()
            meta = json.loads((folder / "kernel-metadata.json").read_text())
            self.assertTrue(meta["enable_internet"])
            self.assertTrue(meta["is_private"])
            self.assertIn("width=720, height=1280, fps=24", src)
            # Evaluate trusted generated literals only, not user input or the notebook itself.
            import ast
            tree = ast.parse(src)
            vals = {}
            for stmt in tree.body:
                if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id in {"JOB", "VOICE", "PLAN"}:
                    value = ast.literal_eval(stmt.value.args[0])
                    vals[stmt.targets[0].id] = json.loads(gzip.decompress(base64.b64decode(value)))
            self.assertEqual(vals, {"JOB": JOB, "VOICE": voice, "PLAN": plan})
            self.assertNotIn(JOB["prompt"], src)

    def test_reject_wrong_shot_narration_before_decode_or_browser(self):
        plan = direct_job(JOB)
        voice = {"model": "gemini-3.8-flash-tts", "voice": "Charon", "verified": True,
                 "tracks": [{"shot_id": "wrong", "text": "other", "mp3": ""}]}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(VoiceError, "match every spoken shot"):
                render_studio_job(JOB, Path(tmp), shot_plan=plan, voice_bundle=voice)

    def test_preserves_unknown_script_and_rejects_overlong_script(self):
        plan = direct_job(JOB)
        self.assertEqual(" ".join(s["narration"] for s in plan["shots"]), JOB["prompt"])
        with self.assertRaisesRegex(ValueError, "not be truncated"):
            direct_job({**JOB, "prompt": " ".join(["One line."] * 29)})

if __name__ == "__main__":
    unittest.main()
