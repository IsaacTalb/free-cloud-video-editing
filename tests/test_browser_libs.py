import json, os, tarfile, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from studio.browser_libs import ARCHIVE, REQUIRED, MANIFEST, install_browser_libs,browser_env
from studio.runtime_pack import RuntimeSetupError,sha256_file,wrap_archive

class BrowserLibsTests(unittest.TestCase):
    def test_verified_addon_scopes_loader_path(self):
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ,{'LD_LIBRARY_PATH':'host-lib'},clear=False):
            root=Path(t);src=root/'src';src.mkdir();lib=src/'lib';lib.mkdir()
            for name in REQUIRED:(lib/name).write_text('fixture')
            (src/'browser-libs.json').write_text(json.dumps(MANIFEST))
            with tarfile.open(root/ARCHIVE,'w:gz') as tf:
                for name in ('lib','browser-libs.json'):tf.add(src/name,arcname=name)
            (root/(ARCHIVE+'.sha256')).write_text(sha256_file(root/ARCHIVE))
            data=root/'data';wrap_archive(root/ARCHIVE,data)
            with patch('platform.freedesktop_os_release',return_value={'ID':'ubuntu','VERSION_ID':'24.04'}),patch('platform.machine',return_value='x86_64'):
                target=install_browser_libs(data);self.assertTrue((target/REQUIRED[0]).is_file());self.assertEqual(browser_env()['LD_LIBRARY_PATH'],str(target)+os.pathsep+'host-lib');self.assertEqual(os.environ['LD_LIBRARY_PATH'],'host-lib')
                (data/(ARCHIVE+'.sha256')).write_text('0'*64)
                with self.assertRaisesRegex(RuntimeSetupError,'checksum'):install_browser_libs(data)
    def test_existing_browser_pack_still_supported(self):
        with tempfile.TemporaryDirectory() as t:self.assertIsNone(install_browser_libs(t))
