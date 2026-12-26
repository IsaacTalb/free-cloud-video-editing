"""Verified supplemental Ubuntu 24.04 browser-only shared libraries."""
from __future__ import annotations
import atexit
import json
import os
import platform
import shutil
import tarfile
import tempfile
from pathlib import Path
from studio.runtime_pack import RuntimeSetupError, has_archive, verified_archive

ARCHIVE='studio-browser-libs.tar.gz'
REQUIRED=('libXcomposite.so.1','libatk-1.0.so.0','libatk-bridge-2.0.so.0','libatspi.so.0')
PACKAGES=('libxcomposite1','libatk1.0-0t64','libatk-bridge2.0-0t64','libatspi2.0-0t64','libxi6','libxtst6','libxfixes3')
MANIFEST={'format':1,'os':'ubuntu','version':'24.04','machine':'x86_64','packages':list(PACKAGES)}


def install_browser_libs(folder):
    folder=Path(folder)
    if not has_archive(folder,ARCHIVE):
        if any((folder/name).exists() for name in (ARCHIVE,ARCHIVE+'.pack',ARCHIVE+'.sha256')):
            raise RuntimeSetupError('Browser library pack or its checksum is missing.')
        # Existing runtime packs work on hosts with their native dependencies.
        return None
    info=platform.freedesktop_os_release()
    if info.get('ID')!='ubuntu' or info.get('VERSION_ID')!='24.04' or platform.machine()!='x86_64':
        raise RuntimeSetupError('Browser library pack requires Ubuntu 24.04 x86_64.')
    dest=Path(tempfile.mkdtemp(prefix='studio-browser-libs-'))
    atexit.register(shutil.rmtree,dest,ignore_errors=True)
    try:
        with verified_archive(folder,ARCHIVE,20_000_000,'Browser library pack') as archive, tarfile.open(archive,'r:gz') as tf:
            item=tf.getmember('browser-libs.json')
            if not item.isfile() or item.size>4096 or json.load(tf.extractfile(item))!=MANIFEST:
                raise RuntimeSetupError('Browser library pack manifest mismatch.')
            tf.extractall(dest,filter='data')
        directory=dest/'lib'
        if not all((directory/name).is_file() for name in REQUIRED):
            raise RuntimeSetupError('Browser library pack is incomplete.')
    except RuntimeSetupError:
        raise
    except (OSError,ValueError,IndexError,KeyError,TypeError,tarfile.TarError):
        raise RuntimeSetupError('Browser library pack is invalid.') from None
    os.environ['STUDIO_BROWSER_LIBS_PATH']=str(directory)
    return directory


def browser_env():
    env=dict(os.environ)
    directory=env.get('STUDIO_BROWSER_LIBS_PATH')
    if directory:
        # Apply only to Chromium/its subprocesses, never Python/KittenTTS/FFmpeg.
        env['LD_LIBRARY_PATH']=directory+(os.pathsep+env['LD_LIBRARY_PATH'] if env.get('LD_LIBRARY_PATH') else '')
    return env
