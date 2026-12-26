"""Offline KittenTTS 2 Nano English narration; CPU only, no remote requests."""
from __future__ import annotations

import atexit
import json
import os
import re
import select
import shutil
import subprocess
import sys
import tarfile
import tempfile
import wave
from pathlib import Path

from studio.runtime_pack import DATASET, runtime_manifest, sha256_file, RuntimeSetupError

MODEL_ID = "KittenML/kitten-tts-2-nano"
REVISION = "0843ae614780b04e4260c91b601e374c4b81250d"
SDK = "kittenml==0.9.9"
ARCHIVE = "kitten-nano-english.tar.gz"
CHECKSUM = ARCHIVE + ".sha256"
VOICES = ("Danny", "Max", "Otis", "Vincent", "Grace", "Eleanor", "Martha", "Serena", "Iris", "Edith")
ALIASES = {"male": "Danny", "female": "Grace", **{v.lower(): v for v in VOICES}}
DEFAULT_VOICE = "Danny"
# Torch comes from the Kaggle image and is used for English G2P (not ONNX audio inference).
REQUIREMENTS = (
    "numpy==2.2.3", "onnxruntime==1.23.2", "transformers==4.57.6",
    "misaki>=0.9.4,<1", "spacy>=3.8,<3.9", "num2words",
    "soundfile", "phonemizer>=3.4", "espeakng_loader",
    "en-core-web-sm==3.8.0",
)
SPACY_WHEEL = "https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"


def select_voice(prompt, default=DEFAULT_VOICE):
    """A leading [voice:female] or [voice:Danny] is control data, not narration."""
    text = prompt.strip()
    if text.lower().startswith("[voice:"):
        match = re.match(r"^\[voice:([^\]]+)\]\s*", text, re.I)
        if not match:
            raise ValueError("Invalid voice selector; use [voice:male] or [voice:female].")
        default = match.group(1).strip()
        text = text[match.end():]
    voice = ALIASES.get((default or DEFAULT_VOICE).lower())
    if not voice or not text:
        raise ValueError("Choose a supported Kitten voice and provide a script.")
    return voice, text


def manifest():
    return {**runtime_manifest(), "python": "3.12", "portable": True, "model": MODEL_ID, "revision": REVISION, "sdk": SDK,
            "language": "en", "weights": "int8"}


def find_voice_pack(dataset, input_root=Path("/kaggle/input")):
    if not DATASET.fullmatch(dataset):
        raise RuntimeSetupError("Set KAGGLE_KITTEN_DATASET to your private owner/dataset-slug.")
    owner, slug = dataset.split("/")
    root = Path(input_root)
    for folder in (root / slug, root / "datasets" / owner / slug):
        if (folder / ARCHIVE).is_file() and (folder / CHECKSUM).is_file():
            return folder
    raise RuntimeSetupError("KittenTTS voice pack not found in the attached dataset.")


def install_voice_pack(folder):
    """Verify and extract a portable Python 3.12 CPU voice environment."""
    folder = Path(folder)
    archive = folder / ARCHIVE
    dest = Path(tempfile.mkdtemp(prefix="kitten-voice-"))
    atexit.register(shutil.rmtree, dest, ignore_errors=True)
    try:
        digest = (folder / CHECKSUM).read_text(encoding="ascii").strip()
        if not re.fullmatch(r"[0-9a-f]{64}", digest) or not 0 < archive.stat().st_size < 1_000_000_000 or sha256_file(archive) != digest:
            raise RuntimeSetupError("Kitten voice pack checksum/size mismatch.")
        with tarfile.open(archive, "r:gz") as tf:
            item = tf.getmember("kitten.json")
            if not item.isfile() or item.size > 4096 or json.load(tf.extractfile(item)) != manifest():
                raise RuntimeSetupError("Kitten voice pack does not match the model or platform.")
            tf.extractall(dest, filter="data")
    except RuntimeSetupError:
        raise
    except (OSError, ValueError, IndexError, KeyError, TypeError, tarfile.TarError):
        raise RuntimeSetupError("Kitten voice archive is missing or invalid.") from None
    if not (dest / "python/bin/python3.12").is_file() or not (dest / "deps").is_dir() or not (dest / "model/config.json").is_file():
        raise RuntimeSetupError("Kitten portable runtime is incomplete.")
    return dest


class PortableKittenSpeech:
    """One private local subprocess per job. Python 3.12 is isolated from Kaggle 3.13."""
    def __init__(self, pack, voice=DEFAULT_VOICE):
        self.voice = ALIASES.get(voice.lower())
        if not self.voice:
            raise RuntimeSetupError("Unsupported English KittenTTS voice.")
        pack = Path(pack)
        env = {**os.environ, "PYTHONPATH": str(pack / "deps") + os.pathsep + str(Path(__file__).resolve().parents[1]),
               "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
               "HF_HUB_DISABLE_TELEMETRY": "1", "TOKENIZERS_PARALLELISM": "false",
               "CUDA_VISIBLE_DEVICES": "", "PYTHONNOUSERSITE": "1"}
        env.pop("PYTHONHOME", None)
        self.proc = subprocess.Popen(
            [str(pack / "python/bin/python3.12"), "-s", "-m", "studio.kitten_worker", str(pack / "model"), self.voice],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=None, text=True, env=env, bufsize=1)
        atexit.register(self.close)
        ready = self._receive(180)
        if ready.get("metadata") != self.metadata:
            self.close()
            raise RuntimeSetupError("Kitten portable voice failed preflight.")

    @property
    def metadata(self):
        return {"engine": "kitten-tts", "model": MODEL_ID, "voice": self.voice,
                "label": f"KittenTTS 2 Nano INT8 ({self.voice})", "fallback": False}

    def _receive(self, seconds):
        readable, _, _ = select.select([self.proc.stdout], [], [], seconds)
        if not readable:
            self.close()
            raise RuntimeSetupError("Kitten portable voice timed out.")
        try:
            reply = json.loads(self.proc.stdout.readline())
        except (ValueError, OSError):
            self.close()
            raise RuntimeSetupError("Kitten portable voice stopped; inspect the private notebook log.") from None
        if reply.get("error"):
            self.close()
            raise RuntimeSetupError("Kitten portable voice failed; inspect the private notebook log.")
        return reply

    def synthesize(self, text, dest):
        self.proc.stdin.write(json.dumps({"text": text, "dest": str(dest)}) + "\n")
        self.proc.stdin.flush()
        reply = self._receive(180)
        return float(reply["duration"])

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()


class KittenSpeech:
    def __init__(self, model_path, voice=DEFAULT_VOICE, *, model=None):
        self.voice = ALIASES.get(voice.lower())
        if not self.voice:
            raise ValueError("Unsupported English KittenTTS voice.")
        if model is None:
            # This direct class supports local folders and avoids initializing other engines.
            import torch
            torch.set_num_threads(2)
            from kittenml.kittentts2_tiny import KittenTTS2Tiny
            model = KittenTTS2Tiny(str(model_path), backend="onnx", device="cpu", weights="int8", threads=2)
        self.model = model
        if int(model.sample_rate) != 24000 or self.voice not in model.available_voices["en"]:
            raise RuntimeSetupError("Kitten model sample rate or requested voice is unavailable.")

    @property
    def metadata(self):
        return {"engine": "kitten-tts", "model": MODEL_ID, "voice": self.voice,
                "label": f"KittenTTS 2 Nano INT8 ({self.voice})", "fallback": False}

    def synthesize(self, text, dest):
        import numpy as np
        # The pack deliberately includes only English model files. Fail honestly on Burmese or other scripts.
        import unicodedata
        if any(c.isalpha() and "LATIN" not in unicodedata.name(c, "") for c in text):
            raise RuntimeError("The installed Kitten Nano voice pack supports English text only.")
        out = np.asarray(self.model.generate(text, voice=self.voice, language="en"), dtype=np.float32).reshape(-1)
        if not 0 < out.size <= 90 * 24000 or not np.isfinite(out).all() or np.max(np.abs(out)) < 1e-5:
            raise RuntimeError("Kitten voice produced invalid or silent audio.")
        raw = Path(dest).with_suffix(".24k.wav")
        pcm = (np.clip(out, -1, 1) * 32767).astype("<i2")
        with wave.open(str(raw), "wb") as file:
            file.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            file.writeframes(pcm.tobytes())
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-ar", "48000", "-ac", "1", str(dest)],
                       check=True, timeout=60)
        return out.size / 24000.0
