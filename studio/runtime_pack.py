"""Install a creator-provided offline Kaggle browser runtime in temporary storage."""
from __future__ import annotations

import atexit
from contextlib import contextmanager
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
PACK_MAGIC = b"CLOUDSTUDIOPACK1\n"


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


def has_archive(folder, archive):
    folder = Path(folder)
    return ((folder / (archive + '.pack')).is_file() or (folder / archive).is_file()) and (folder / (archive + '.sha256')).is_file()


@contextmanager
def verified_archive(folder, archive, max_bytes, label):
    """Read our opaque data container or legacy tar.gz, verifying original SHA-256."""
    folder = Path(folder)
    checksum = (folder / (archive + '.sha256')).read_text(encoding='ascii').strip().split()[0]
    if not re.fullmatch(r'[0-9a-f]{64}', checksum):
        raise RuntimeSetupError(f'{label} archive checksum/size mismatch.')
    wrapped = folder / (archive + '.pack')
    if wrapped.is_file():
        if not len(PACK_MAGIC) < wrapped.stat().st_size <= max_bytes + len(PACK_MAGIC):
            raise RuntimeSetupError(f'{label} archive checksum/size mismatch.')
        with tempfile.TemporaryDirectory(prefix='studio-pack-unwrapped-') as tmp:
            raw = Path(tmp) / archive
            with wrapped.open('rb') as source, raw.open('wb') as target:
                if source.read(len(PACK_MAGIC)) != PACK_MAGIC:
                    raise RuntimeSetupError(f'{label} archive container invalid.')
                shutil.copyfileobj(source, target, length=1 << 20)
            if sha256_file(raw) != checksum:
                raise RuntimeSetupError(f'{label} archive checksum/size mismatch.')
            yield raw
    else:
        raw = folder / archive
        if not 0 < raw.stat().st_size <= max_bytes or sha256_file(raw) != checksum:
            raise RuntimeSetupError(f'{label} archive checksum/size mismatch.')
        yield raw


def wrap_archive(source, output):
    """Create a data container that Kaggle retains instead of expanding on upload."""
    source, output = Path(source), Path(output)
    if source.name not in ('studio-runtime.tar.gz', 'kitten-nano-english.tar.gz', 'studio-browser-libs.tar.gz'):
        raise ValueError('Select a verified studio tar.gz artifact.')
    output.mkdir(parents=True, exist_ok=True)
    wrapped = output / (source.name + '.pack')
    checksum = source.parent / (source.name + '.sha256')
    # Never replace an existing upload unless it is an explicit fresh output folder.
    with verified_archive(source.parent, source.name, 1_000_000_000, 'Studio pack') as raw:
        with raw.open('rb') as inp, wrapped.open('xb') as out:
            out.write(PACK_MAGIC)
            shutil.copyfileobj(inp, out, length=1 << 20)
    if checksum.resolve() != (output / checksum.name).resolve():
        shutil.copyfile(checksum, output / checksum.name)
    return wrapped


def find_pack(dataset, input_root=Path("/kaggle/input")):
    if not DATASET.fullmatch(dataset):
        raise RuntimeSetupError("Invalid KAGGLE_RUNTIME_DATASET; expected owner/dataset-slug.")
    owner, slug = dataset.split("/")
    root = Path(input_root)
    for folder in (root / slug, root / "datasets" / owner / slug):
        if has_archive(folder, ARCHIVE):
            return folder
    raise RuntimeSetupError("Offline runtime files not found in the attached Kaggle dataset; upload .pack and checksum.")


def unpack_runtime(folder, destination):
    """Verify pack integrity, reject mismatched runtime, and safely extract."""
    folder, destination = Path(folder), Path(destination)
    try:
        with verified_archive(folder, ARCHIVE, MAX_PACK_BYTES, 'Offline runtime') as archive, tarfile.open(archive, 'r:gz') as tf:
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
