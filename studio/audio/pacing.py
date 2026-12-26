"""Pitch-preserving short-form narration pacing; speech is never truncated."""
from __future__ import annotations
import math
import subprocess
from pathlib import Path
import numpy as np
from studio.audio.mixer import _read_wav_mono, _write_wav_mono
from studio.audio.sfx_library import SAMPLE_RATE

DEFAULT_SPEED = 1.3

def parse_speed(value=None):
    speed = float(value or DEFAULT_SPEED)
    if not math.isfinite(speed) or not 1.0 <= speed <= 1.9:
        raise ValueError("NARRATION_SPEED must be between 1.0 and 1.9")
    return speed

def compact_pauses(samples, sr=SAMPLE_RATE):
    """Shorten only sustained near-silence, keeping consonants/breaths and tiny word breaks."""
    if not len(samples):
        raise ValueError("Empty speech")
    block = max(1, round(sr * .01))
    padded = np.pad(samples, (0, (-len(samples)) % block))
    rms = np.sqrt(np.mean(padded.reshape(-1, block).astype(np.float64)**2, axis=1))
    # Low absolute AND relative threshold; never treat ordinary quiet syllables as silence.
    threshold = min(.0032, max(.00025, float(rms.max()) * .018))
    quiet = rms < threshold
    edges = np.flatnonzero(np.diff(np.r_[False, quiet, False]))
    cuts = []
    for a, b in zip(edges[::2], edges[1::2]):
        start, end = a*block, min(len(samples), b*block)
        leading, trailing = start == 0, end == len(samples)
        if end-start < sr*(.035 if leading or trailing else .14):
            continue
        keep = round(sr * (.018 if leading or trailing else .055))
        if leading:
            cuts.append((start, end-keep))
        elif trailing:
            cuts.append((start+keep, end))
        else:
            cuts.append((start+keep//2, end-(keep-keep//2)))
    if not cuts:
        return samples.copy()
    chunks = []
    cursor = 0
    for start, end in cuts:
        if end <= start:
            continue
        chunks.append(samples[cursor:start])
        cursor = end
    chunks.append(samples[cursor:])
    result = np.concatenate(chunks)
    if len(result) < .05*sr or np.max(np.abs(result)) < 1e-5:
        raise ValueError("No voiced samples after pause processing")
    return result

def prepare_narration(path: Path, speed=DEFAULT_SPEED):
    """Compact gaps, then perform pitch-preserving tempo adjustment and measure decoded audio."""
    speed = parse_speed(speed)
    original = _read_wav_mono(path, SAMPLE_RATE)
    compact = compact_pauses(original)
    raw = path.with_suffix(".paced-input.wav")
    result = path.with_suffix(".paced.wav")
    _write_wav_mono(raw, compact)
    if speed == 1.0:
        raw.replace(path)
    else:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af",
                        f"atempo={speed:.4f}", "-ar", str(SAMPLE_RATE), "-ac", "1", str(result)],
                       check=True, timeout=60)
        result.replace(path)
        raw.unlink()
    actual = _read_wav_mono(path, SAMPLE_RATE)
    if not len(actual) or not np.isfinite(actual).all() or np.max(abs(actual)) < 1e-5:
        raise RuntimeError("Paced narration is silent or invalid")
    return actual, (len(original)-len(compact))/SAMPLE_RATE
