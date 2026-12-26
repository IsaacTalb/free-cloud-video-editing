"""Build the Linux Kaggle runtime release, without user jobs or credentials."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from studio.bootstrap import REQUIREMENTS
from studio.runtime_pack import ARCHIVE, CHECKSUM, runtime_manifest, sha256_file


def build(output):
    manifest = runtime_manifest()
    if manifest["platform"] != "linux" or manifest["machine"] != "x86_64":
        raise SystemExit("Build on Linux x86_64 with the target Kaggle Python version.")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="studio-pack-") as tmp:
        root = Path(tmp)
        wheels = root / "wheelhouse"
        browsers = root / "browsers"
        wheels.mkdir()
        requirements = [*REQUIREMENTS, "edge-tts==7.4.2"]
        subprocess.run([sys.executable, "-m", "pip", "download", "--only-binary=:all:",
                        "--dest", str(wheels), *requirements], check=True, timeout=600)
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium", "--only-shell"],
                       env={**os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(browsers)},
                       check=True, timeout=600)
        (root / "runtime.json").write_text(json.dumps(manifest), encoding="utf-8")
        archive = output / ARCHIVE
        with tarfile.open(archive, "w:gz", compresslevel=6) as tf:
            for name in ("runtime.json", "wheelhouse", "browsers"):
                tf.add(root / name, arcname=name)
        (output / CHECKSUM).write_text(sha256_file(archive) + "\n", encoding="ascii")
        print("Built runtime archive:", archive.stat().st_size, "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args().output)
