"""Build English Nano INT8 plus a relocatable CPU Python 3.12 environment."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from studio.kitten_voice import ARCHIVE, CHECKSUM, MODEL_ID, REVISION, SDK, REQUIREMENTS, SPACY_WHEEL, manifest
from studio.runtime_pack import sha256_file

PYTHON = "3.12.12"
TORCH = "torch==2.9.1"


def build(output):
    from huggingface_hub import snapshot_download
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    info = manifest()
    if info["platform"] != "linux" or info["machine"] != "x86_64":
        raise SystemExit("Build on Linux x86_64.")
    with tempfile.TemporaryDirectory(prefix="kitten-pack-") as tmp:
        root = Path(tmp)
        uv = shutil.which("uv")
        if not uv:
            raise SystemExit("Install uv to build the portable Python environment.")
        uv_env = {**os.environ, "UV_PYTHON_INSTALL_DIR": str(root / "managed")}
        subprocess.run([uv, "python", "install", PYTHON, "--no-bin"], env=uv_env, check=True, timeout=300)
        py = Path(subprocess.check_output([uv, "python", "find", "--managed-python", PYTHON], env=uv_env,
                                          text=True, timeout=30).strip()).resolve()
        # A managed python-build-standalone installation is relocatable.
        shutil.copytree(py.parent.parent, root / "python", symlinks=True)
        python = root / "python/bin/python3.12"
        deps = root / "deps"
        deps.mkdir()
        install = [uv, "pip", "install", "--python", str(python), "--target", str(deps)]
        subprocess.run([*install, "--index-url", "https://download.pytorch.org/whl/cpu", TORCH],
                       check=True, timeout=600)
        subprocess.run([*install, *REQUIREMENTS[:-1], SPACY_WHEEL], check=True, timeout=600)
        subprocess.run([*install, "--no-deps", SDK], check=True, timeout=120)
        model = root / "model"
        snapshot_download(repo_id=MODEL_ID, revision=REVISION, local_dir=model, token=False,
                          allow_patterns=["config.json", "vocab.json", "voices_en.npz",
                                          "kitten_tts_2_nano_en.onnx", "g2p/**", "README.md", "LICENSE*"])
        shutil.rmtree(model / ".cache", ignore_errors=True)
        for name in ("config.json", "vocab.json", "voices_en.npz", "kitten_tts_2_nano_en.onnx",
                     "g2p/cmu_misaki_us.json", "g2p/g2p_bart_en_us/model.safetensors"):
            if not (model / name).is_file():
                raise RuntimeError(f"Expected model asset missing: {name}")
        # Remove caches and developer-only binaries, not package licenses or required libraries.
        for name in ("python", "deps"):
            for cache in (root / name).rglob("__pycache__"):
                shutil.rmtree(cache, ignore_errors=True)
        (root / "kitten.json").write_text(json.dumps(info), encoding="utf-8")
        (root / "NOTICE.txt").write_text(f"KittenML {MODEL_ID} @ {REVISION}; Apache-2.0 model/voices/G2P. Third-party Python, dependency and model files retain individual licenses.\n")
        archive = output / ARCHIVE
        with tarfile.open(archive, "w:gz", compresslevel=3) as tf:
            for name in ("kitten.json", "NOTICE.txt", "python", "deps", "model"):
                tf.add(root / name, arcname=name)
        (output / CHECKSUM).write_text(sha256_file(archive) + "\n", encoding="ascii")
        print("Built Kitten English voice pack:", archive.stat().st_size, "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    build(parser.parse_args().output)
