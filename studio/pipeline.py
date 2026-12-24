"""End-to-end studio render pipeline (3D Three.js + distinct 2D styles + multitrack audio)."""
from __future__ import annotations

import base64
import json
import math
import os
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

from runner.gemini_voice import VoiceError, verify_voice_selection
from studio.audio.mixer import _read_wav_mono, build_multitrack_mix, estimate_word_chunks
from studio.audio.sfx_library import SAMPLE_RATE
from studio.capture import capture_plan_to_video
from studio.director import direct_job
from studio.schema import validate_plan

THREE_D_STYLES = frozenset({"blocky", "mechanical", "physics", "noir", "hybrid", "map", "parallax"})


def _ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        timeout=30,
    )
    return float(out.decode("utf-8").strip())


def _synthesize_local_tts(text: str, dest_wav: Path, network: bool = False) -> float:
    """Explicit offline draft TTS (Flite/eSpeak NG) or optional opt-in edge-tts."""
    if network:
        import asyncio
        import edge_tts
        mp3 = dest_wav.with_suffix(".mp3")
        asyncio.run(edge_tts.Communicate(text, "en-US-GuyNeural").save(str(mp3)))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ar", str(SAMPLE_RATE), "-ac", "1", str(dest_wav)], check=True, timeout=60)
        return _ffprobe_duration(dest_wav)

    clean = text.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "—": "-", "–": "-", "…": "..."}))
    if not clean.isascii():
        raise RuntimeError("Offline English voice cannot narrate this text. Enable a suitable voice provider.")
    txt = dest_wav.with_suffix(".txt")
    txt.write_text(clean, encoding="utf-8")

    # Prefer eSpeak NG with natural slightly slower cadence (-s 158) if present; fallback to flite
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    if espeak:
        raw = dest_wav.with_suffix(".raw.wav")
        subprocess.run([espeak, "-v", "en-us", "-s", "158", "-p", "46", "-f", str(txt), "-w", str(raw)], check=True, timeout=60)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-ar", str(SAMPLE_RATE), "-ac", "1", str(dest_wav)], check=True, timeout=60)
        return _ffprobe_duration(dest_wav)

    # Try FFmpeg flite filter
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"flite=voice=slt:textfile={txt}", "-ar", str(SAMPLE_RATE), "-ac", "1", str(dest_wav)],
            check=True, timeout=60,
        )
        return _ffprobe_duration(dest_wav)
    except (subprocess.SubprocessError, OSError) as exc:
        raise RuntimeError("No offline speech engine available (install espeak-ng or enable Gemini 3.8 Flash TTS).") from exc


def render_studio_job(
    job: dict[str, Any],
    out_dir: Path,
    shot_plan: dict[str, Any] | None = None,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    voice_bundle: dict[str, Any] | None = None,
    network: bool = False,
    use_gpu: bool = False,
    save_keyframes: bool = True,
    env: dict[str, str] | None = None,
    sfx_dir: Path | None = None,
) -> dict[str, Any]:
    """Render a complete validated MP4 Short with audio, captions, contact sheet, and QA."""
    out_dir.mkdir(parents=True, exist_ok=True)
    # 1. Verify explicit voice selection — NEVER silently fall back from Gemini!
    voice_meta = verify_voice_selection(voice_bundle, network=network, env=env)

    # 2. Direct or validate shot plan
    plan = validate_plan(shot_plan) if shot_plan is not None else direct_job(job, target_fps=fps)
    if plan["style"] != job.get("style"):
        raise ValueError("Shot plan style must match the approved job")
    plan["target_fps"] = fps
    shots = plan["shots"]

    # 3. Synthesize/decode speech per shot & align shot duration + caption chunks to ACTUAL speech!
    with tempfile.TemporaryDirectory(prefix="studio-run-") as tmp:
        work = Path(tmp)
        shot_wavs: list[Path | None] = []
        spoken_cursor = 0
        gemini_tracks = voice_bundle.get("tracks", []) if voice_bundle is not None else []
        global_t = 0.0
        if voice_bundle is not None:
            expected = [(s["id"], s["narration"]) for s in shots if s["narration"] and not s["is_silent_beat"]]
            actual = [(t.get("shot_id"), t.get("text")) for t in gemini_tracks]
            if expected != actual or voice_bundle.get("verified") is not True:
                raise VoiceError("Gemini bundle must match every spoken shot exactly.")

        for i, shot in enumerate(shots):
            text = (shot.get("narration") or "").strip()
            if shot.get("is_silent_beat") or not text:
                shot_wavs.append(None)
                shot["caption_chunks"] = []
                global_t += shot["duration"]
                continue

            wav_path = work / f"shot_{i:02d}.wav"
            if voice_bundle is not None:
                if spoken_cursor >= len(gemini_tracks):
                    raise VoiceError("Gemini voice bundle has fewer tracks than spoken shots.")
                track = gemini_tracks[spoken_cursor]
                spoken_cursor += 1
                mp3 = work / f"shot_{i:02d}.mp3"
                mp3.write_bytes(base64.b64decode(track["mp3"], validate=True))
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ar", str(SAMPLE_RATE), "-ac", "1", str(wav_path)], check=True, timeout=60)
                speech_dur = _ffprobe_duration(wav_path)
            else:
                speech_dur = _synthesize_local_tts(text, wav_path, network=network)

            # Align shot duration to actual speech + lead pause + deliberate hold tail!
            lead = float(shot.get("lead_pause", 0.06))
            hold = float(shot.get("hold_tail", 0.22))
            shot["duration"] = round(math.ceil(max(1.2, lead + speech_dur + hold) * fps) / fps, 6)
            if shot["duration"] > 25:
                raise RuntimeError("Narration shot exceeds 25 seconds; split the line.")
            samples = _read_wav_mono(wav_path, SAMPLE_RATE)
            shot["caption_chunks"] = estimate_word_chunks(text, global_t + lead, speech_dur, samples, SAMPLE_RATE)
            shot_wavs.append(wav_path)
            global_t += shot["duration"]

        plan["total_duration"] = round(global_t, 6)
        if plan["total_duration"] > 90.0:
            raise RuntimeError(f"Rendered duration {plan['total_duration']}s exceeds 90s cap")

        # 4. Build editable separated narration.wav + sfx.wav + normalized mix.wav + cue sheet
        cue_sheet = build_multitrack_mix(plan, shot_wavs, out_dir=out_dir, sfx_dir=sfx_dir)
        mix_wav = out_dir / "mix.wav"

        # 5. Deterministic Three.js/WebGL2 or distinct 2D Canvas frame capture
        video_only = work / "video_only.mp4"
        contact_sheet = out_dir / "contact_sheet.jpg"
        keyframes_dir = (out_dir / "keyframes") if save_keyframes else None
        cap_stats = capture_plan_to_video(
            plan=plan,
            video_only_path=video_only,
            contact_sheet_path=contact_sheet,
            keyframes_dir=keyframes_dir,
            width=width,
            height=height,
            fps=fps,
            use_gpu=use_gpu,
        )

        # 6. Mux H.264 + AAC MP4 with faststart
        output_mp4 = out_dir / "video.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(video_only), "-i", str(mix_wav),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SAMPLE_RATE),
                "-shortest", "-movflags", "+faststart", str(output_mp4),
            ],
            check=True, timeout=180,
        )

        # 7. Full decode & stream verification QA
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(output_mp4), "-f", "null", "-"], check=True, timeout=180)
        probe = json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(output_mp4)],
            timeout=30,
        ))
        vstream = next(s for s in probe["streams"] if s["codec_type"] == "video")
        astream = next(s for s in probe["streams"] if s["codec_type"] == "audio")
        v_dur = float(vstream.get("duration") or probe["format"]["duration"])
        a_dur = float(astream.get("duration") or probe["format"]["duration"])
        av_sync_ms = round(abs(v_dur - a_dur) * 1000.0, 1)
        bytes_size = output_mp4.stat().st_size

        if not (vstream["codec_name"] == "h264" and int(vstream["width"]) == width
                and int(vstream["height"]) == height and astream["codec_name"] == "aac"
                and 0 < bytes_size < 49_000_000 and av_sync_ms <= 100
                and cue_sheet["loudness"]["no_clipping"]):
            raise RuntimeError("Final MP4 failed technical QA")

        # Persist shot plan for reproducibility & review
        (out_dir / "shot_plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")

        tier = "3D WebGL (Three.js)" if plan["style"] in THREE_D_STYLES else "2D procedural animation (Canvas)"
        qa = {
            "job_id": job.get("id", "local"),
            "profile": plan["style"],
            "tier": tier,
            "engine_mode": cap_stats["mode"],
            "webgl_renderer": cap_stats["webgl_renderer"],
            "gpu_requested": use_gpu,
            "software_webgl": (cap_stats["mode"] == "webgl2" and any(x in cap_stats["webgl_renderer"].lower() for x in ("swiftshader", "llvmpipe", "software"))),
            "duration": round(float(probe["format"]["duration"]), 3),
            "width": width,
            "height": height,
            "fps": fps,
            "beats": len(shots),
            "shots": len(shots),
            "bytes": bytes_size,
            "verified_decode": True,
            "av_sync_delta_ms": av_sync_ms,
            "voice": voice_meta["label"],
            "voice_engine": voice_meta["engine"],
            "voice_model": voice_meta["model"],
            "voice_name": voice_meta["voice"],
            "voice_fallback": voice_meta["fallback"],
            "captions": "estimated phrase timing from speech waveform; not ASR-aligned word timestamps",
            "loudness": cue_sheet["loudness"],
            "sfx_cue_count": sum(c["asset"] != "silence" for c in cue_sheet["sfx_cues"]),
            "intentional_silence_count": sum(c["asset"] == "silence" for c in cue_sheet["sfx_cues"]),
            "artifacts": {
                "video": "video.mp4",
                "contact_sheet": "contact_sheet.jpg",
                "audio_cue_sheet": "audio_cue_sheet.json",
                "shot_plan": "shot_plan.json",
                "narration_track": "narration.wav",
                "sfx_track": "sfx.wav",
            },
            "benchmark": {
                "render_seconds": cap_stats["render_seconds"],
                "frames": cap_stats["frames"],
                "frames_per_second": cap_stats["frames_per_second"],
                "ms_per_frame": cap_stats["ms_per_frame"],
                "use_gpu": cap_stats["use_gpu"],
            },
            "console_errors": cap_stats["console_errors"],
        }
        (out_dir / "qa.json").write_text(json.dumps(qa, indent=2) + "\n", encoding="utf-8")
        return qa
