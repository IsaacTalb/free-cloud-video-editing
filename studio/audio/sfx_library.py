"""Indexed, creator-owned SFX library with provenance and procedural synthesis.

Every built-in sound asset is synthesized locally from deterministic numpy
mathematics (zero external scraping, zero copyrighted samples, zero API calls).
Users can also register authorized local WAV/MP3/OGG assets with recorded
license/provenance metadata into ``assets/sfx/manifest.json``.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import wave
from pathlib import Path
from typing import Any

import numpy as np

SAMPLE_RATE = 44100
ROOT = Path(__file__).resolve().parents[2]
SFX_DIR = ROOT / "assets" / "sfx"
MANIFEST_PATH = SFX_DIR / "manifest.json"

CATEGORIES = (
    "footsteps",
    "doors",
    "objects",
    "cloth",
    "impacts",
    "ambience",
    "ui",
    "reveals",
    "comedy",
)


def _save_wav(path: Path, samples: np.ndarray, sr: int = SAMPLE_RATE) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if peak > 0.98:
        samples = samples * (0.95 / peak)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    return {
        "file": path.name,
        "duration": round(len(pcm) / sr, 3),
        "sample_rate": sr,
        "channels": 1,
        "sha256_prefix": digest,
        "bytes": path.stat().st_size,
    }


def _rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def _bandpass_simple(x: np.ndarray, sr: int, low_hz: float, high_hz: float) -> np.ndarray:
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), d=1.0 / sr)
    mask = np.zeros_like(freqs)
    lo_ok = freqs >= low_hz
    hi_ok = freqs <= high_hz
    mask[lo_ok & hi_ok] = 1.0
    # Smooth edges to prevent ringing
    lo_t = (freqs >= max(1.0, low_hz * 0.7)) & (freqs < low_hz)
    hi_t = (freqs > high_hz) & (freqs <= high_hz * 1.3)
    if np.any(lo_t):
        mask[lo_t] = 0.5 - 0.5 * np.cos(np.pi * (freqs[lo_t] - low_hz * 0.7) / (0.3 * low_hz))
    if np.any(hi_t):
        mask[hi_t] = 0.5 + 0.5 * np.cos(np.pi * (freqs[hi_t] - high_hz) / (0.3 * high_hz))
    return np.fft.irfft(spec * mask, n=len(x))


def _env_ad(n: int, attack_s: float, decay_s: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    t = np.arange(n) / sr
    att = np.clip(t / max(1e-4, attack_s), 0.0, 1.0)
    dec = np.exp(-np.maximum(0.0, t - attack_s) / max(1e-4, decay_s))
    return att * dec


def _synth_keyboard_clicks(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 1.15
    y = np.zeros(int(sr * dur))
    r = _rng(101)
    times = [0.04, 0.14, 0.25, 0.32, 0.44, 0.56, 0.67, 0.76, 0.90, 1.01]
    for i, t0 in enumerate(times):
        start = int(t0 * sr)
        n = int(0.055 * sr)
        if start + n >= len(y):
            break
        t = np.arange(n) / sr
        pitch = 1600.0 + (r.random() - 0.5) * 420.0 + (180 if i == len(times) - 1 else 0)
        # Mechanical tactile switch: crisp high click + plastic bottom-out thock
        noise = _bandpass_simple(r.standard_normal(n), sr, 1800, 6200) * _env_ad(n, 0.001, 0.006, sr)
        thock = np.sin(2 * np.pi * (190 + (i % 3) * 28) * t) * _env_ad(n, 0.0015, 0.014, sr)
        click = np.sin(2 * np.pi * pitch * t) * _env_ad(n, 0.0008, 0.004, sr)
        y[start:start + n] += (0.45 * noise + 0.38 * thock + 0.18 * click) * (0.78 + 0.25 * r.random())
    return y * 0.85


def _synth_door_click(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 0.78
    n = int(sr * dur)
    y = np.zeros(n)
    r = _rng(202)
    # Latch click
    m1 = int(0.06 * sr)
    s1 = int(0.05 * sr)
    t1 = np.arange(m1) / sr
    y[s1:s1 + m1] += _bandpass_simple(r.standard_normal(m1), sr, 900, 4800) * _env_ad(m1, 0.001, 0.009, sr) * 0.7
    y[s1:s1 + m1] += np.sin(2 * np.pi * 620 * t1) * _env_ad(m1, 0.001, 0.012, sr) * 0.35
    # Subtle wood latch release
    s2 = int(0.16 * sr)
    m2 = int(0.11 * sr)
    t2 = np.arange(m2) / sr
    y[s2:s2 + m2] += np.sin(2 * np.pi * 165 * t2) * _env_ad(m2, 0.003, 0.032, sr) * 0.55
    # Very gentle hinge creak (restrained, realistic)
    s3 = int(0.28 * sr)
    m3 = int(0.42 * sr)
    t3 = np.arange(m3) / sr
    freq_sweep = 420.0 + 95.0 * np.sin(2 * np.pi * 3.1 * t3)
    phase = 2 * np.pi * np.cumsum(freq_sweep) / sr
    creak = (np.sin(phase) * 0.5 + np.sin(2 * phase) * 0.22) * np.sin(np.pi * t3 / 0.42) ** 1.4
    y[s3:s3 + m3] += _bandpass_simple(creak, sr, 300, 1200) * 0.24
    return y * 0.9


def _synth_room_tone(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 4.0
    n = int(sr * dur)
    r = _rng(303)
    raw = r.standard_normal(n)
    # Soft warm HVAC / computer-fan distant room tone, seamless loop fade
    bed = _bandpass_simple(raw, sr, 65, 290) * 0.14
    t = np.arange(n) / sr
    hum = (np.sin(2 * np.pi * 60.0 * t) * 0.025 + np.sin(2 * np.pi * 120.0 * t) * 0.012)
    out = bed + hum
    fade = int(0.25 * sr)
    win = np.linspace(0.0, 1.0, fade)
    out[:fade] = out[:fade] * win + out[-fade:] * (1.0 - win)
    return out * 0.55


def _synth_footsteps_wood(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 1.65
    y = np.zeros(int(sr * dur))
    r = _rng(404)
    for i, t0 in enumerate([0.08, 0.52, 0.96, 1.38]):
        s = int(t0 * sr)
        n = int(0.14 * sr)
        t = np.arange(n) / sr
        f = 115.0 + (i % 2) * 18.0
        heel = np.sin(2 * np.pi * f * t) * _env_ad(n, 0.002, 0.028, sr)
        scrape = _bandpass_simple(r.standard_normal(n), sr, 350, 1600) * _env_ad(n, 0.004, 0.032, sr)
        y[s:s + n] += (heel * 0.65 + scrape * 0.25) * (0.8 + 0.2 * (i % 2))
    return y * 0.85


def _synth_cloth_rustle(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 0.55
    n = int(sr * dur)
    r = _rng(505)
    t = np.arange(n) / sr
    shape = np.sin(np.pi * t / dur) ** 1.6
    y = _bandpass_simple(r.standard_normal(n), sr, 500, 2600) * shape * 0.35
    return y


def _synth_paper_sign(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 0.62
    n = int(sr * dur)
    r = _rng(606)
    y = np.zeros(n)
    for s0, ln in [(0.02, 0.14), (0.20, 0.11), (0.35, 0.19)]:
        s = int(s0 * sr)
        m = int(ln * sr)
        t = np.arange(m) / sr
        env = np.sin(np.pi * t / ln) ** 1.2
        y[s:s + m] += _bandpass_simple(r.standard_normal(m), sr, 1400, 5200) * env * 0.32
    return y


def _synth_soft_thud(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 0.42
    n = int(sr * dur)
    t = np.arange(n) / sr
    r = _rng(707)
    freq = 92.0 * np.exp(-t * 6.0) + 42.0
    body = np.sin(2 * np.pi * np.cumsum(freq) / sr) * _env_ad(n, 0.003, 0.085, sr)
    air = _bandpass_simple(r.standard_normal(n), sr, 120, 620) * _env_ad(n, 0.002, 0.035, sr) * 0.25
    return (body * 0.8 + air) * 0.85


def _synth_coin_exchange(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 0.52
    n = int(sr * dur)
    y = np.zeros(n)
    for t0, f in [(0.03, 2180.0), (0.11, 2760.0), (0.18, 3290.0)]:
        s = int(t0 * sr)
        m = min(n - s, int(0.28 * sr))
        t = np.arange(m) / sr
        tone = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 1.48 * t)) * _env_ad(m, 0.001, 0.085, sr)
        y[s:s + m] += tone * 0.35
    return y


def _synth_pc_power_on(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 1.0
    n = int(sr * dur)
    t = np.arange(n) / sr
    r = _rng(808)
    # Soft button click
    click_n = int(0.03 * sr)
    click = _bandpass_simple(r.standard_normal(click_n), sr, 900, 3800) * _env_ad(click_n, 0.001, 0.006, sr) * 0.45
    y = np.zeros(n)
    y[:click_n] += click
    # Gentle rising fan spin-up + subtle boot chime
    sweep = np.linspace(55.0, 145.0, n)
    fan = np.sin(2 * np.pi * np.cumsum(sweep) / sr) * np.clip(t / 0.4, 0, 1) * np.exp(-np.maximum(0, t - 0.5) * 1.4) * 0.14
    air = _bandpass_simple(r.standard_normal(n), sr, 180, 950) * np.clip(t / 0.55, 0, 1) * 0.08
    chime_s = int(0.18 * sr)
    chime_n = int(0.45 * sr)
    tc = np.arange(chime_n) / sr
    chime = (np.sin(2 * np.pi * 523.25 * tc) * 0.5 + np.sin(2 * np.pi * 659.25 * tc) * 0.35) * _env_ad(chime_n, 0.008, 0.18, sr) * 0.22
    y += fan + air
    y[chime_s:chime_s + chime_n] += chime
    return y * 0.9


def _synth_ui_chime(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 0.36
    n = int(sr * dur)
    t = np.arange(n) / sr
    y = (np.sin(2 * np.pi * 784.0 * t) * 0.55 + np.sin(2 * np.pi * 1046.5 * t) * 0.32) * _env_ad(n, 0.004, 0.095, sr)
    return y * 0.45


def _synth_reveal_swell(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 1.15
    n = int(sr * dur)
    t = np.arange(n) / sr
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.3
    chord = (
        np.sin(2 * np.pi * 220.0 * t) * 0.45
        + np.sin(2 * np.pi * 261.63 * t) * 0.35
        + np.sin(2 * np.pi * 329.63 * t) * 0.28
    )
    return chord * env * 0.35


def _synth_comedy_rim(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 0.45
    n = int(sr * dur)
    t = np.arange(n) / sr
    # Restrained dry woody double-tap (not a loud cartoon honk)
    y = np.zeros(n)
    for t0, f in [(0.02, 420.0), (0.16, 315.0)]:
        s = int(t0 * sr)
        m = int(0.11 * sr)
        tm = np.arange(m) / sr
        y[s:s + m] += np.sin(2 * np.pi * f * tm) * _env_ad(m, 0.001, 0.028, sr) * 0.45
    return y


def _synth_meeting_bell(sr=SAMPLE_RATE):
    t = np.arange(int(.55*sr))/sr
    # Single struck metal bell, not a musical phrase.
    return (.38*np.sin(2*np.pi*1190*t)+.16*np.sin(2*np.pi*2860*t))*np.exp(-t*10)*np.minimum(1,t/.005)

def _synth_flashback_whoosh(sr=SAMPLE_RATE):
    n=int(.48*sr); t=np.arange(n)/sr
    noise=_bandpass_simple(_rng(902).standard_normal(n),sr,350,4500)
    return .42*noise*np.sin(np.pi*t/.48)**2

def _synth_alarm_clock(sr=SAMPLE_RATE):
    t=np.arange(int(.65*sr))/sr
    pulse=(np.sin(2*np.pi*7*t)>.25).astype(float)
    return (.25*np.sin(2*np.pi*940*t)+.12*np.sin(2*np.pi*1870*t))*pulse*np.minimum(1,t/.009)*np.minimum(1,(.65-t)/.03)

def _synth_dramatic_impact(sr=SAMPLE_RATE):
    t=np.arange(int(.57*sr))/sr
    phase=2*np.pi*(100*t - 55*t*t)
    noise=_bandpass_simple(_rng(903).standard_normal(len(t)),sr,70,600)
    return (.42*np.sin(phase)+.22*noise)*np.exp(-t*9)*np.minimum(1,t/.006)

BUILTIN_SYNTHS = {
    "meeting_bell": ("ui", "One short notification-like metallic meeting bell", _synth_meeting_bell),
    "flashback_whoosh": ("reveals", "Short airy flashback transition", _synth_flashback_whoosh),
    "alarm_clock": ("ui", "Short alarm clock pulses", _synth_alarm_clock),
    "dramatic_impact": ("impacts", "Short low comedic impact", _synth_dramatic_impact),
    "keyboard_clicks": ("objects", "Restrained mechanical keyboard typing burst", _synth_keyboard_clicks),
    "door_click": ("doors", "Quiet door latch click and gentle hinge movement", _synth_door_click),
    "room_tone_quiet": ("ambience", "Low-level interior room tone / distant PC fan hum", _synth_room_tone),
    "footsteps_wood": ("footsteps", "Four soft footsteps on interior wood floor", _synth_footsteps_wood),
    "cloth_rustle": ("cloth", "Subtle sleeve/blanket fabric movement", _synth_cloth_rustle),
    "paper_sign": ("objects", "Pen-on-paper signature strokes", _synth_paper_sign),
    "desk_thud": ("impacts", "Soft muffled bump / head slump onto desk", _synth_soft_thud),
    "coin_exchange": ("objects", "Small subtle coin/payment clink", _synth_coin_exchange),
    "pc_power_on": ("ui", "Soft power button click, fan spin-up, boot chime", _synth_pc_power_on),
    "ui_tick": ("ui", "Minimal dry confirmation chime", _synth_ui_chime),
    "reveal_swell": ("reveals", "Restrained low harmonic reveal bed", _synth_reveal_swell),
    "deadpan_tap": ("comedy", "Subtle dry wooden comedy beat tap", _synth_comedy_rim),
}


def ensure_builtin_library(target_dir: Path | None = None) -> dict[str, Any]:
    """Generate the built-in original procedural SFX catalog if missing."""
    out_dir = target_dir or SFX_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_file = out_dir / "manifest.json"
    entries: dict[str, Any] = {}
    if manifest_file.is_file():
        try:
            existing = json.loads(manifest_file.read_text(encoding="utf-8"))
            if isinstance(existing, dict) and isinstance(existing.get("assets"), dict):
                entries = existing["assets"]
        except json.JSONDecodeError:
            entries = {}

    changed = False
    for asset_id, (category, desc, fn) in BUILTIN_SYNTHS.items():
        wav_path = out_dir / f"{asset_id}.wav"
        if not wav_path.is_file() or asset_id not in entries:
            meta = _save_wav(wav_path, fn(SAMPLE_RATE), SAMPLE_RATE)
            entries[asset_id] = {
                "id": asset_id,
                "category": category,
                "description": desc,
                "license": "CC0 / Original Procedural Synthesis",
                "source": "studio/audio/sfx_library.py (creator-owned local synthesis)",
                "authorized": True,
                **meta,
            }
            changed = True

    manifest = {
        "schema_version": 1,
        "categories": list(CATEGORIES),
        "notes": "All built-in assets are deterministically synthesized in-repo with zero third-party samples or copyrighted music.",
        "assets": dict(sorted(entries.items())),
    }
    if changed or not manifest_file.is_file():
        manifest_file.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def load_manifest(sfx_dir: Path | None = None) -> dict[str, Any]:
    out_dir = sfx_dir or SFX_DIR
    manifest_file = out_dir / "manifest.json"
    if not manifest_file.is_file():
        return ensure_builtin_library(out_dir)
    return json.loads(manifest_file.read_text(encoding="utf-8"))


def resolve_asset_path(asset_id: str, sfx_dir: Path | None = None) -> Path | None:
    out_dir = sfx_dir or SFX_DIR
    manifest = load_manifest(out_dir)
    entry = manifest.get("assets", {}).get(asset_id)
    if not entry or not entry.get("authorized"):
        return None
    candidate = (out_dir / entry["file"]).resolve()
    if candidate.parent != out_dir.resolve() or not candidate.is_file():
        return None
    return candidate


def register_authorized_asset(
    asset_id: str,
    source_path: Path,
    category: str,
    description: str,
    license_name: str,
    provenance: str,
    sfx_dir: Path | None = None,
) -> dict[str, Any]:
    """Import an explicitly authorized local audio file into the indexed library."""
    if category not in CATEGORIES:
        raise ValueError(f"Unsupported category: {category}")
    if not re.fullmatch(r"[a-z0-9_]{1,40}", asset_id):
        raise ValueError("Invalid asset ID")
    if source_path.suffix.lower() not in {".wav", ".mp3", ".ogg"} or not license_name.strip() or not provenance.strip():
        raise ValueError("Authorized WAV, MP3 or OGG with license and provenance required")
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    out_dir = sfx_dir or SFX_DIR
    manifest = load_manifest(out_dir)
    dest = out_dir / f"{asset_id}{source_path.suffix.lower()}"
    if source_path.resolve() != dest.resolve():
        dest.write_bytes(source_path.read_bytes())
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()[:16]
    dur = 0.0
    if dest.suffix.lower() == ".wav":
        with wave.open(str(dest), "rb") as wf:
            dur = round(wf.getnframes() / wf.getframerate(), 3)
    entry = {
        "id": asset_id,
        "category": category,
        "description": description,
        "license": license_name,
        "source": provenance,
        "authorized": True,
        "file": dest.name,
        "duration": dur,
        "sha256_prefix": digest,
        "bytes": dest.stat().st_size,
    }
    manifest["assets"][asset_id] = entry
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return entry


if __name__ == "__main__":
    m = ensure_builtin_library()
    print(f"Prepared {len(m['assets'])} authorized SFX assets in {SFX_DIR}")
