import json
import os
import tempfile
import unittest
from pathlib import Path

from runner import bridge
from studio.director import build_daniel_sleep_pc_plan


class KagglePackagingTests(unittest.TestCase):
    def test_studio_bundle_fits_under_kaggle_limit_and_contains_threejs(self):
        bundle = bridge.build_studio_bundle()
        self.assertGreater(bundle["bytes"], 50_000)
        self.assertLess(len(bundle["b64"]), 950_000)
        self.assertEqual(len(bundle["sha256"]), 64)

    def test_private_studio_kernel_has_no_secrets_and_compiles(self):
        job = {
            "id": "abcdef123456",
            "style": "blocky",
            "kind": "script",
            "prompt": "'; import os; os.system('echo PWNED')\nDaniel sells his sleep.",
            "profile": {"preview": "blocky", "direction": "blocky 3D story"},
            "run_token": "SUPER_SECRET_RELAY_TOKEN",
        }
        plan = build_daniel_sleep_pc_plan(style="blocky", fps=24)
        old_env = os.environ.copy()
        try:
            os.environ["KAGGLE_GPU"] = "false"
            os.environ["GEMINI_API_KEY"] = "SECRET_GEMINI_KEY_NEVER_EMBED"
            os.environ["TELEGRAM_BOT_TOKEN"] = "SECRET_TG_TOKEN_NEVER_EMBED"
            os.environ["RUNNER_SECRET"] = "SECRET_RUNNER_NEVER_EMBED"
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                ref = bridge.make_kernel(job, folder, "test-owner", shot_plan=plan, engine="studio")
                meta = json.loads((folder / "kernel-metadata.json").read_text(encoding="utf-8"))
                src = (folder / "render.py").read_text(encoding="utf-8")
                compile(src, "render.py", "exec")
                self.assertTrue(meta["is_private"])
                self.assertFalse(meta["enable_gpu"])
                self.assertFalse(meta["enable_internet"])
                self.assertEqual(ref, "test-owner/cloud-video-abcdef123456")
                self.assertNotIn("SECRET_GEMINI_KEY_NEVER_EMBED", src)
                self.assertNotIn("SECRET_TG_TOKEN_NEVER_EMBED", src)
                self.assertNotIn("SECRET_RUNNER_NEVER_EMBED", src)
                self.assertNotIn("SUPER_SECRET_RELAY_TOKEN", src)
                self.assertNotIn("os.system('echo PWNED')", src)
        finally:
            os.environ.clear()
            os.environ.update(old_env)


if __name__ == "__main__":
    unittest.main()
