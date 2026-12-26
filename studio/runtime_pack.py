"""Install a creator-provided offline Kaggle browser runtime in temporary storage."""
from __future__ import annotations

import atexit
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ARCHIVE = "studio-runtime.tar.gz"
CHECKSUM = ARCHIVE + ".sha256"
FORMAT = 1
DATASET = re.compile(r"^[A-Za-z0-9_-]+/[A-Za-z0-9_-]+$")
MAX_PACK_BYTES = 800_000_000


class RuntimeSetupError(RuntimeError):
    """Safe, non-secret explanation of an unavailable studio runtime."""


def runtime_manifest():
    return {
        "format": FORMAT,
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "platform": platform.system().lower(),
        "machine": platform.machine().lower(),
        "playwright": "1.58.0",
    }


def sha256_file(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def find_pack(dataset, input_root=Path("/kaggle/input")):
    if not DATASET.fullmatch(dataset):
        raise RuntimeSetupError("Invalid KAGGLE_RUNTIME_DATASET; expected owner/dataset-slug.")
    owner, slug = dataset.split("/")
    root = Path(input_root)
    for folder in (root / slug, root / "datasets" / owner / slug):
        if (folder / ARCHIVE).is_file() and (folder / CHECKSUM).is_file():
            return folder
    raise RuntimeSetupError("Offline runtime files not found in the attached Kaggle dataset.")


def unpack_runtime(folder, destination):
    """Verify pack integrity, reject mismatched runtime, and safely extract."""
    folder, destination = Path(folder), Path(destination)
    archive = folder / ARCHIVE
    try:
        expected = (folder / CHECKSUM).read_text(encoding="ascii").strip().split()[0]
        if (not re.fullmatch(r"[a-f0-9]{64}", expected)
                or not 0 < archive.stat().st_size <= MAX_PACK_BYTES
                or sha256_file(archive) != expected):
            raise RuntimeSetupError("Offline runtime archive checksum/size mismatch.")
        with tarfile.open(archive, "r:gz") as tf:
            member = tf.getmember("runtime.json")
            if not member.isfile() or member.size > 4096:
                raise RuntimeSetupError("Invalid offline runtime manifest.")
            manifest = json.load(tf.extractfile(member))
            if manifest != runtime_manifest():
                raise RuntimeSetupError("Offline runtime Python/platform mismatch; rebuild for the Kaggle image.")
            tf.extractall(destination, filter="data")
    except RuntimeSetupError:
        raise
    except (OSError, ValueError, IndexError, KeyError, TypeError, tarfile.TarError):
        raise RuntimeSetupError("Offline runtime archive is missing or invalid.") from None
    if not (destination / "wheelhouse").is_dir() or not (destination / "browsers").is_dir():
        raise RuntimeSetupError("Offline runtime is missing wheels or Chromium.")


def install_pack(folder, requirements, *, run=subprocess.run):
    """No network access: pip reads only the verified wheelhouse."""
    dest = Path(tempfile.mkdtemp(prefix="studio-runtime-"))
    atexit.register(shutil.rmtree, dest, ignore_errors=True)
    unpack_runtime(folder, dest)
    target = dest / "python"
    command = [
        sys.executable, "-m", "pip", "--disable-pip-version-check", "install",
        "--no-index", "--only-binary=:all:", "--find-links", str(dest / "wheelhouse"),
        "--target", str(target), *requirements,
    ]
    try:
        run(command, check=True, timeout=300)
    except (subprocess.SubprocessError, OSError):
        raise RuntimeSetupError("Offline wheel installation failed; check the pack Python version.") from None
    sys.path.insert(0, str(target))
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(dest / "browsers")
    os.environ["STUDIO_PLAYWRIGHT_BROWSER"] = "true"
    return dest
