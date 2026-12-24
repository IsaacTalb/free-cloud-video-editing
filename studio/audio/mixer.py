"""Voice-first multitrack audio mixer, loudness normalizer, and cue sheet builder.

Produces:
- narration.wav  (editable isolated narration track)
- sfx.wav        (editable isolated SFX/ambience track with speech ducking)
- mix.wav        (two-pass loudnorm final master, -14 LUFS / -1.5 dBTP)
- audio_cue_sheet.json (timed cues, provenance, loudness & clipping verification)
"""
from __future__ import annotations

import json
import math
import subprocess
import wave
from pathlib import Path
from typing import Any

import numpy as np

from studio.audio.sfx_library import SAMPLE_RATE, ensure_builtin_library, load_manifest, resolve_asset_path


def _read_wav_mono(path: Path, target_sr: int = SAMPLE_RATE) -> np.ndarray:
    """Decode any audio file supported by FFmpeg to float32 mono PCM."""
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(path),
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(target_sr), "-",
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=60)
    if res.returncode != 0:
        raise RuntimeError(f"Failed to decode audio: {path.name}")
    return np.frombuffer(res.stdout, dtype="<f4").copy()


def _write_wav_mono(path: Path, data: np.ndarray, sr: int = SAMPLE_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(data, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def _speech_envelope(narration: np.ndarray, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Compute a smooth 0..1 speech activity envelope for ducking SFX/ambience."""
    if narration.size == 0:
        return np.zeros(0, dtype=np.float32)
    win = max(1, int(sr * 0.04))
    sq = narration.astype(np.float64) ** 2
    padded = np.pad(sq, (win // 2, win - 1 - win // 2))
    prefix = np.concatenate(([0.0], np.cumsum(padded, dtype=np.float64)))
    rms = np.sqrt(np.maximum(0.0, (prefix[win:] - prefix[:-win]) / win))
    active = np.clip((rms - 0.012) / 0.045, 0.0, 1.0)
    # Release smoothing ~220ms so ducking never pumps harshly
    smooth = np.zeros_like(active)
    att = math.exp(-128.0 / max(1.0, sr * 0.015))
    rel = math.exp(-128.0 / max(1.0, sr * 0.220))
    val = 0.0
    for i in range(0, len(active), 128):
        target = float(np.max(active[i:i + 128]))
        coeff = att if target > val else rel
        val = coeff * val + (1.0 - coeff) * target
        smooth[i:i + 128] = val
    return smooth.astype(np.float32)


def measure_loudness(path: Path) -> dict[str, Any]:
    """Measure integrated LUFS, true peak dBTP, and LRA using FFmpeg ebur128/loudnorm."""
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False, timeout=90)
    stderr = res.stderr
    start = stderr.rfind("{")
    end = stderr.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(stderr[start:end + 1])
            return {
                "input_i": float(data.get("input_i", -99.0)),
                "input_tp": float(data.get("input_tp", -99.0)),
                "input_lra": float(data.get("input_lra", 0.0)),
                "input_thresh": float(data.get("input_thresh", -99.0)),
                "target_offset": float(data.get("target_offset", 0.0)),
            }
        except (ValueError, json.JSONDecodeError):
            pass
    return {"input_i": -99.0, "input_tp": -99.0, "input_lra": 0.0, "input_thresh": -99.0, "target_offset": 0.0}


def estimate_word_chunks(text: str, start_s: float, speech_dur_s: float, wav_samples: np.ndarray | None = None, sr: int = SAMPLE_RATE) -> list[dict[str, Any]]:
    """Build speech-timed caption chunks aligned to actual audio energy bounds."""
    words = text.split()
    if not words:
        return []
    # Trim leading/trailing silence using actual waveform energy if available
    eff_start = 0.0
    eff_end = max(0.1, speech_dur_s)
    if wav_samples is not None and wav_samples.size > int(sr * 0.1):
        abs_w = np.abs(wav_samples)
        thr = max(0.01, float(np.max(abs_w)) * 0.06)
        idx = np.nonzero(abs_w >= thr)[0]
        if idx.size > 0:
            eff_start = float(idx[0]) / sr
            eff_end = max(eff_start + 0.1, float(idx[-1]) / sr)
    span = max(0.1, eff_end - eff_start)

    # Group into mobile-readable 2–4 word phrases
    groups: list[list[str]] = []
    cur: list[str] = []
    for w in words:
        cur.append(w)
        if len(cur) >= 4 or (len(cur) >= 2 and w.endswith((",", ".", "!", "?", "—", ":"))):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)

    # Weight chunk duration by character count + punctuation pause weight
    weights = []
    for g in groups:
        chars = sum(len(w) for w in g) + len(g)
        last = g[-1]
        pause_bonus = 4.0 if last.endswith((".", "!", "?")) else (2.0 if last.endswith((",", ":", ";")) else 0.0)
        weights.append(chars + pause_bonus)
    total_w = sum(weights) or 1.0

    chunks = []
    cursor = start_s + eff_start
    for g, wt in zip(groups, weights):
        dur = span * (wt / total_w)
        chunks.append({
            "text": " ".join(g),
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
        })
        cursor += dur
    return chunks


def build_multitrack_mix(
    plan: dict[str, Any],
    shot_wavs: list[Path | None],
    out_dir: Path,
    sfx_dir: Path | None = None,
    duck_db: float = -10.5,
    voice_group_ends: dict[int, int] | None = None,
) -> dict[str, Any]:
    """Assemble isolated narration.wav, sfx.wav, normalized mix.wav, and cue sheet."""
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = ensure_builtin_library(sfx_dir)
    assets_meta = manifest.get("assets", {})

    shots = plan["shots"]
    voice_group_ends = voice_group_ends or {}
    total_dur = sum(s["duration"] for s in shots)
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))

    narration_track = np.zeros(total_samples, dtype=np.float32)
    sfx_track = np.zeros(total_samples, dtype=np.float32)

    cue_sheet_cues: list[dict[str, Any]] = []
    speech_windows: list[dict[str, Any]] = []
    shot_cursor = 0.0

    for i, shot in enumerate(shots):
        shot_start = shot_cursor
        shot_end = shot_start + shot["duration"]
        wav_path = shot_wavs[i] if i < len(shot_wavs) else None

        if wav_path is not None and wav_path.is_file() and not shot.get("is_silent_beat"):
            clip = _read_wav_mono(wav_path, SAMPLE_RATE)
            # Soft micro fade-in/out to prevent clicks at edit boundaries
            fade_n = min(len(clip) // 4, int(0.015 * SAMPLE_RATE))
            if fade_n > 0:
                clip[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
                clip[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
            lead_offset = int(shot.get("lead_pause", 0.0) * SAMPLE_RATE)
            start_idx = int(shot_start * SAMPLE_RATE) + lead_offset
            end_shot = voice_group_ends.get(i, i)
            clip_end = shot_start + sum(s["duration"] for s in shots[i:end_shot+1])
            max_len = max(0, int(round(clip_end * SAMPLE_RATE)) - start_idx)
            place_n = min(len(clip), max_len)
            if place_n > 0 and start_idx < total_samples:
                end_idx = min(total_samples, start_idx + place_n)
                narration_track[start_idx:end_idx] += clip[:end_idx - start_idx]
            speech_windows.append({
                "shot_id": shot["id"],
                "shot_ids": [s["id"] for s in shots[i:end_shot+1]],
                "speaker": shot.get("speaker", "narrator"),
                "start": round(shot_start + shot.get("lead_pause", 0.0), 3),
                "end": round(shot_start + shot.get("lead_pause", 0.0) + len(clip) / SAMPLE_RATE, 3),
                "direction": shot.get("voice_direction", ""),
            })

        # Place purposeful SFX cues for this shot
        for cue in shot.get("sfx", []):
            at = min(float(cue.get("at", 0.0)), max(0.0, shot["duration"] - 0.1))
            abs_t = shot_start + at
            if cue["category"] == "silence" or cue["asset"] == "silence":
                cue_sheet_cues.append({
                    "shot_id": shot["id"],
                    "category": "silence",
                    "asset": "silence",
                    "at": round(abs_t, 3),
                    "duration": round(float(cue.get("duration", shot["duration"])), 3),
                    "gain_db": -96.0,
                    "reason": cue.get("reason", "Intentional comedic/dramatic silence"),
                    "license": "n/a",
                })
                continue

            asset_path = resolve_asset_path(cue["asset"], sfx_dir)
            if asset_path is None:
                raise RuntimeError("Planned SFX asset missing or unauthorized")
            sfx_clip = _read_wav_mono(asset_path, SAMPLE_RATE)
            target_len = int(float(cue.get("duration", 0.0)) * SAMPLE_RATE)
            if cue["category"] == "ambience" and cue.get("loop"):
                target_len = int((shot["duration"] - at) * SAMPLE_RATE)
            if cue.get("loop") and target_len > 0 and len(sfx_clip) > 0:
                reps = int(math.ceil(target_len / len(sfx_clip)))
                sfx_clip = np.tile(sfx_clip, reps)[:target_len]
                # Smooth fade in/out for ambience beds
                fn = min(len(sfx_clip) // 4, int(0.18 * SAMPLE_RATE))
                if fn > 0:
                    sfx_clip[:fn] *= np.linspace(0.0, 1.0, fn, dtype=np.float32)
                    sfx_clip[-fn:] *= np.linspace(1.0, 0.0, fn, dtype=np.float32)
            elif target_len > 0 and target_len < len(sfx_clip):
                sfx_clip = sfx_clip[:target_len]

            gain = _db_to_lin(float(cue.get("gain_db", -14.0)))
            start_idx = int(abs_t * SAMPLE_RATE)
            if 0 <= start_idx < total_samples and len(sfx_clip) > 0:
                end_idx = min(total_samples, int(shot_end * SAMPLE_RATE), start_idx + len(sfx_clip))
                sfx_clip = sfx_clip[:max(0, end_idx - start_idx)]
                fade_n = min(len(sfx_clip), int(0.025 * SAMPLE_RATE))
                if fade_n:
                    sfx_clip[-fade_n:] *= np.linspace(1, 0, fade_n, dtype=np.float32)
                sfx_track[start_idx:end_idx] += sfx_clip[:end_idx - start_idx] * gain

            meta = assets_meta.get(cue["asset"], {})
            cue_sheet_cues.append({
                "shot_id": shot["id"],
                "category": cue["category"],
                "asset": cue["asset"],
                "file": meta.get("file", ""),
                "at": round(abs_t, 3),
                "duration": round(len(sfx_clip) / SAMPLE_RATE, 3),
                "gain_db": float(cue.get("gain_db", -14.0)),
                "duck_under_speech": bool(cue.get("duck_under_speech", True)),
                "reason": cue.get("reason", ""),
                "license": meta.get("license", "unknown"),
                "source": meta.get("source", "unknown"),
            })

        shot_cursor = shot_end

    # Duck SFX beneath speech so narration is always crystal-clear first
    env = _speech_envelope(narration_track, SAMPLE_RATE)
    duck_lin = _db_to_lin(duck_db)
    gain_curve = 1.0 - env * (1.0 - duck_lin)
    sfx_ducked = (sfx_track * gain_curve).astype(np.float32)

    # Zero-out SFX inside explicit intentional silence beats (unless cue is inside non-silent area)
    t_cursor = 0.0
    for shot in shots:
        if shot.get("is_silent_beat"):
            a = int(t_cursor * SAMPLE_RATE)
            b = min(total_samples, int((t_cursor + shot["duration"]) * SAMPLE_RATE))
            fade = min((b - a) // 4, int(0.05 * SAMPLE_RATE))
            sfx_ducked[a:b] = 0.0
            if fade > 0 and a >= fade:
                sfx_ducked[a - fade:a] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        t_cursor += shot["duration"]

    narration_wav = out_dir / "narration.wav"
    sfx_wav = out_dir / "sfx.wav"
    premix_wav = out_dir / "premix.wav"
    mix_wav = out_dir / "mix.wav"

    _write_wav_mono(narration_wav, narration_track, SAMPLE_RATE)
    _write_wav_mono(sfx_wav, sfx_ducked, SAMPLE_RATE)

    combined = narration_track + sfx_ducked
    peak_raw = float(np.max(np.abs(combined))) if combined.size else 0.0
    if peak_raw > 0.95:
        combined = combined * (0.95 / peak_raw)
    _write_wav_mono(premix_wav, combined, SAMPLE_RATE)

    # Two-pass EBU R128 loudness normalization (-14 LUFS, -1.5 dBTP)
    stats = measure_loudness(premix_wav)
    if stats["input_i"] > -70.0:
        af = (
            f"loudnorm=I=-14:TP=-1.5:LRA=7:"
            f"measured_I={stats['input_i']:.2f}:measured_TP={stats['input_tp']:.2f}:"
            f"measured_LRA={stats['input_lra']:.2f}:measured_thresh={stats['input_thresh']:.2f}:"
            f"offset={stats['target_offset']:.2f}:linear=true:print_format=summary"
        )
    else:
        af = "anull"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(premix_wav), "-af", af, "-ar", str(SAMPLE_RATE), "-ac", "1", str(mix_wav)],
        check=True, timeout=90,
    )
    final_stats = measure_loudness(mix_wav)
    final_pcm = _read_wav_mono(mix_wav, SAMPLE_RATE)
    final_peak = float(np.max(np.abs(final_pcm))) if final_pcm.size else 0.0
    clipped_samples = int(np.sum(np.abs(final_pcm) >= 0.999))

    cue_sheet = {
        "schema_version": 1,
        "total_duration": round(total_dur, 3),
        "tracks": {
            "narration": narration_wav.name,
            "sfx": sfx_wav.name,
            "master": mix_wav.name,
        },
        "loudness": {
            "target_lufs": -14.0,
            "target_true_peak_dbtp": -1.5,
            "measured_lufs": round(final_stats["input_i"], 2),
            "measured_true_peak_dbtp": round(final_stats["input_tp"], 2),
            "measured_lra": round(final_stats["input_lra"], 2),
            "peak_linear": round(final_peak, 4),
            "clipped_samples": clipped_samples,
            "no_clipping": clipped_samples == 0 and final_peak < 0.999,
        },
        "ducking_db": duck_db,
        "speech_windows": speech_windows,
        "sfx_cues": cue_sheet_cues,
    }
    (out_dir / "audio_cue_sheet.json").write_text(json.dumps(cue_sheet, indent=2) + "\n", encoding="utf-8")
    try:
        premix_wav.unlink(missing_ok=True)
    except OSError:
        pass
    return cue_sheet
