"""Offline pack integrity, mount discovery and private kernel attachment tests."""
import json
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from runner import bridge
from studio import runtime_pack


class RuntimePackTests(unittest.TestCase):
    def fixture(self, root, manifest=None):
        folder = root / "source"
        folder.mkdir()
        (folder / "runtime.json").write_text(json.dumps(manifest or runtime_pack.runtime_manifest()))
        for name in ("wheelhouse", "browsers"):
            (folder / name).mkdir()
            (folder / name / "fixture").write_text("fixture only")
        with tarfile.open(root / runtime_pack.ARCHIVE, "w:gz") as tf:
            for name in ("runtime.json", "wheelhouse", "browsers"):
                tf.add(folder / name, arcname=name)
        (root / runtime_pack.CHECKSUM).write_text(runtime_pack.sha256_file(root / runtime_pack.ARCHIVE))

    def test_unpack_and_reject_digest_or_version_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            runtime_pack.unpack_runtime(root, root / "target")
            self.assertTrue((root / "target/wheelhouse/fixture").is_file())
            (root / runtime_pack.CHECKSUM).write_text("0" * 64)
            with self.assertRaisesRegex(runtime_pack.RuntimeSetupError, "checksum"):
                runtime_pack.unpack_runtime(root, root / "bad")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root, {**runtime_pack.runtime_manifest(), "python": "0.0"})
            with self.assertRaisesRegex(runtime_pack.RuntimeSetupError, "platform mismatch"):
                runtime_pack.unpack_runtime(root, root / "bad")

    def test_find_pack_both_kaggle_mount_layouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for mount in (root / "runtime", root / "datasets" / "owner" / "runtime"):
                mount.mkdir(parents=True)
                for name in (runtime_pack.ARCHIVE, runtime_pack.CHECKSUM):
                    (mount / name).touch()
                self.assertEqual(runtime_pack.find_pack("owner/runtime", root), mount)
                for name in (runtime_pack.ARCHIVE, runtime_pack.CHECKSUM):
                    (mount / name).unlink()
            with self.assertRaisesRegex(runtime_pack.RuntimeSetupError, "not found"):
                runtime_pack.find_pack("owner/runtime", root)

    def test_offline_install_pip_has_no_index_and_uses_local_paths(self):
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            old_path = list(sys.path)
            calls = []
            try:
                with patch.dict(os.environ, {}, clear=False):
                    dest = runtime_pack.install_pack(root, ["playwright==1.58.0"], run=lambda argv, **kwargs: calls.append(argv))
                    self.assertIn("--no-index", calls[0])
                    self.assertNotIn("--index-url", calls[0])
                    self.assertEqual(calls[0][calls[0].index("--find-links")+1], str(dest / "wheelhouse"))
                    self.assertEqual(os.environ["PLAYWRIGHT_BROWSERS_PATH"], str(dest / "browsers"))
            finally:
                sys.path[:] = old_path

    def test_offline_kernel_attaches_runtime_and_disables_browser_network(self):
        job = {"id": "abcdef123456", "style": "blocky", "kind": "script", "prompt": "A robot walks.", "profile": {}}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "KAGGLE_RUNTIME_DATASET": "creator/runtime-pack",
            "KAGGLE_INSTALL_BROWSER": "true",
        }):
            root = Path(tmp)
            bridge.make_kernel(job, root, "creator")
            meta = json.loads((root / "kernel-metadata.json").read_text())
            self.assertEqual(meta["dataset_sources"], ["creator/runtime-pack"])
            self.assertTrue(meta["is_private"])
            self.assertFalse(meta["enable_internet"])
            source = (root / "render.py").read_text()
            self.assertIn("runtime_dataset='creator/runtime-pack'", source)
            compile(source, "render.py", "exec")
            bridge.make_kernel(job, root, "creator", network=True)
            self.assertTrue(json.loads((root / "kernel-metadata.json").read_text())["enable_internet"])
        with patch.dict(os.environ, {"KAGGLE_RUNTIME_DATASET": "../bad"}):
            with self.assertRaisesRegex(bridge.StageFailure, "Invalid KAGGLE_RUNTIME_DATASET"):
                bridge.runtime_dataset_setting("studio")

    def test_opaque_container_preserves_integrity_after_kaggle_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.fixture(root)
            mount=root/'datasets'/'owner'/'runtime';mount.mkdir(parents=True)
            wrapped=runtime_pack.wrap_archive(root/runtime_pack.ARCHIVE,mount)
            self.assertTrue(wrapped.read_bytes().startswith(runtime_pack.PACK_MAGIC))
            self.assertEqual(runtime_pack.find_pack('owner/runtime',root),mount)
            runtime_pack.unpack_runtime(mount,root/'installed')
            self.assertTrue((root/'installed/browsers/fixture').is_file())
            wrapped.write_bytes(wrapped.read_bytes()[:-1]+b'!')
            with self.assertRaisesRegex(runtime_pack.RuntimeSetupError,'checksum'):
                runtime_pack.unpack_runtime(mount,root/'bad')
