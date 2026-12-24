"""Opt-in Gemini 3.8 Flash TTS on the GitHub runner. Only compressed audio reaches Kaggle.

Policy:
- Never silently substitute an inferior robotic voice if Gemini is enabled and fails.
- Never retry an ambiguous or failed external TTS request that may incur usage.
- Expose exact model/voice verification metadata in the returned bundle.
"""
import base64
import io
import os
import math
import re
import time
import subprocess
import tempfile
import wave
from pathlib import Path

import requests
from renderer import split_beats

MODELS = {"gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"}
VOICES = {"Charon", "Kore", "Puck", "Aoede", "Fenrir", "Zephyr", "Achernar", "Orus", "Leda"}
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
MAX_REQUESTS = 16
DEFAULT_RPM = 2
MAX_AUDIO_BYTES = 480_000


class VoiceError(Exception):
    """Sanitized error, suitable for the private job status."""


def quota_reason(response):
    """Use only allowlisted quota categories/numeric retry hints, never provider raw text."""
    try:
        payload = response.json()
    except (ValueError, requests.RequestException):
        payload = {}
    error = payload.get("error", {}) if isinstance(payload, dict) else {}
    details = error.get("details", []) if isinstance(error, dict) else []
    if not isinstance(details, list):
        details = []
    daily = minute = False
    retry_seconds = None
    for detail in details:
        if not isinstance(detail, dict):
            continue
        kind = detail.get("@type", "")
        if kind == "type.googleapis.com/google.rpc.QuotaFailure":
            violations = detail.get("violations", [])
            for violation in violations if isinstance(violations, list) else []:
                if not isinstance(violation, dict):
                    continue
                fields = (violation.get("quotaId", ""), violation.get("quotaMetric", ""))
                scope = " ".join(v for v in fields if isinstance(v, str)).lower()
                daily |= "perday" in scope or "per_day" in scope or "daily" in scope
                minute |= "perminute" in scope or "per_minute" in scope or "minute" in scope
        elif kind == "type.googleapis.com/google.rpc.RetryInfo":
            hint = detail.get("retryDelay", "")
            if isinstance(hint, str) and re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,9})?s", hint):
                retry_seconds = math.ceil(float(hint[:-1]))
    if daily:
        return "daily project quota reached (resets midnight Pacific)"
    label = "per-minute project rate limit reached" if minute else "quota or rate limit reached"
    if retry_seconds and retry_seconds <= 86400:
        label += f" (provider suggests waiting {retry_seconds}s)"
    return label


def generate_wav(text, key, model, voice, style, post=requests.post):
    body = {
        "model": model,
        "input": [{"type": "user_input", "content": [{"type": "text", "text": text,
                  "annotations": [{"type": "speech_metadata", "style": style}]}]}],
        "response_format": {"type": "audio", "mime_type": "audio/wav"},
        "generation_config": {"speech_config": [{"voice": voice}]},
        "store": False,
    }
    try:
        answer = post(
            ENDPOINT,
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json=body,
            timeout=(15, 90),
            allow_redirects=False,
        )
    except requests.RequestException:
        raise VoiceError("Gemini TTS request outcome uncertain; not retried.") from None
    if answer.status_code != 200:
        reason = {
            400: "invalid voice/model request",
            401: "invalid API key",
            403: "API access denied",
            429: "quota or rate limit reached",
        }.get(answer.status_code, "service error")
        if answer.status_code == 429:
            reason = quota_reason(answer)
        raise VoiceError("Gemini TTS: " + reason + "; not retried.")
    try:
        result = answer.json()
        if result.get("status") != "completed":
            raise ValueError()
        blocks = [
            b for step in result["steps"] if step.get("type") == "model_output"
            for b in step.get("content", []) if b.get("type") == "audio"
        ]
        if len(blocks) != 1 or blocks[0].get("mime_type") != "audio/wav":
            raise ValueError()
        encoded = blocks[0]["data"]
        if len(encoded) > 2_000_000:
            raise ValueError()
        raw = base64.b64decode(encoded, validate=True)
        with wave.open(io.BytesIO(raw), "rb") as stream:
            if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) != (1, 2, 24000):
                raise ValueError()
            seconds = stream.getnframes() / stream.getframerate()
            if not 0.15 <= seconds <= 20:
                raise ValueError()
            samples = stream.readframes(stream.getnframes())
            if not any(samples):
                raise ValueError()
        return raw, seconds
    except (ValueError, KeyError, TypeError, AttributeError, EOFError, wave.Error):
        raise VoiceError("Gemini TTS returned invalid or excessive audio; not retried.") from None


def _default_mood(style: str) -> str:
    if style in {"paint", "deadpan", "hybrid", "blocky"}:
        return "Dry studio narration, brisk and articulate, deadpan comedic timing with natural pauses."
    return "Clean, dry documentary narration, natural and engaging, crisp articulation."


def group_spoken_shots(shot_plan, style, voice, max_words=30):
    """Group adjacent same-speaker narration; keep scene boundaries as data."""
    groups = []
    current = []
    current_voice = current_speaker = None
    chars = shot_plan.get("characters", {})
    def flush():
        nonlocal current
        if not current:
            return
        direction = current[0]["direction"] if len(current) == 1 else (
            _default_mood(style) + " Read every line in order, naturally; do not add words."
        )
        groups.append({
            "text": "\n".join(s["text"] for s in current),
            "voice": current_voice,
            "direction": direction,
            "shot_id": current[0]["shot_id"],
            "segments": [{"shot_id": s["shot_id"], "text": s["text"]} for s in current],
        })
        current = []
    for shot in shot_plan["shots"]:
        text = (shot.get("narration") or "").strip()
        if not text or shot.get("is_silent_beat"):
            flush()
            continue
        speaker = shot.get("speaker", "narrator")
        chosen_voice = chars.get(speaker, {}).get("voice", voice) if speaker != "narrator" else voice
        if chosen_voice not in VOICES:
            chosen_voice = voice
        if current and (chosen_voice != current_voice or speaker != current_speaker
                        or len(current) >= 3 or sum(len(s["text"].split()) for s in current)+len(text.split()) > max_words):
            flush()
        current_voice, current_speaker = chosen_voice, speaker
        current.append({"text": text, "shot_id": shot["id"], "direction": shot.get("voice_direction") or _default_mood(style)})
    flush()
    return groups


def prepare_tracks(job, env=None, post=requests.post, shot_plan=None, *, clock=time.monotonic, sleep=time.sleep):
    """Prepare verified Gemini TTS tracks for a job, or None if not opted in.

    If ENABLE_GEMINI_TTS=true, any missing key, invalid model/voice, quota limit,
    or API failure raises VoiceError instead of falling back silently.
    """
    env = os.environ if env is None else env
    if env.get("ENABLE_GEMINI_TTS", "").lower() != "true":
        return None
    if job["kind"] == "idea":
        raise VoiceError("Gemini voice currently needs a script or scene dialogue; draft the idea as a script first.")
    key = env.get("GEMINI_API_KEY", "")
    model = env.get("GEMINI_TTS_MODEL") or "gemini-3.8-flash-tts"
    voice = env.get("GEMINI_TTS_VOICE") or "Charon"
    try:
        cap = int(env.get("GEMINI_TTS_MAX_REQUESTS") or "12")
    except ValueError:
        raise VoiceError("GEMINI_TTS_MAX_REQUESTS must be an integer from 1 to 16.") from None
    try:
        rpm = int(env.get("GEMINI_TTS_RPM") or str(DEFAULT_RPM))
    except ValueError:
        raise VoiceError("GEMINI_TTS_RPM must be an integer from 1 to 60.") from None
    if not 1 <= rpm <= 60:
        raise VoiceError("GEMINI_TTS_RPM must be an integer from 1 to 60.")
    if not key:
        raise VoiceError("Missing GEMINI_API_KEY repository secret.")
    if model not in MODELS or voice not in VOICES or not 1 <= cap <= MAX_REQUESTS:
        raise VoiceError("Invalid Gemini TTS model, voice or request limit.")

    if shot_plan is not None:
        grouped = env.get("GEMINI_TTS_GROUP_SHOTS", "true").lower() != "false"
        if grouped:
            spoken_items = group_spoken_shots(shot_plan, job["style"], voice)
        else:
            # Preserve optional one-request-per-shot mode while retaining silence boundaries.
            spoken_items = []
            for shot in shot_plan["shots"]:
                if shot.get("is_silent_beat") or not (shot.get("narration") or "").strip():
                    continue
                spoken_items.extend(group_spoken_shots({**shot_plan, "shots": [shot]}, job["style"], voice))
    else:
        try:
            beats = split_beats(job["prompt"], job["kind"])
        except RuntimeError:
            raise VoiceError("Script exceeds the storyboard beat limit.") from None
        mood = _default_mood(job["style"])
        spoken_items = [{"text": b, "voice": voice, "direction": mood, "shot_id": f"beat_{i:02d}"} for i,b in enumerate(beats)]
    if len(spoken_items) > cap:
        raise VoiceError(f"Voice request limit: {len(spoken_items)} narration blocks exceeds {cap}. Shorten script or raise cap to 16.")

    # Never retry an API request that might have incurred usage.
    tracks = []
    elapsed = 0.0
    total_bytes = 0
    # Limit request start times, with one second of safety margin. Never rotate
    # keys, retry 429, or claim this covers other consumers of the same project.
    interval = 60.0 / rpm + 1.0
    last_start = None
    with tempfile.TemporaryDirectory(prefix="gemini-voice-") as folder:
        for i, item in enumerate(spoken_items):
            text, track_voice, direction, shot_id = (item[k] for k in ("text","voice","direction","shot_id"))
            if last_start is not None:
                remaining = max(0.0, last_start + interval - clock())
                if remaining:
                    sleep(remaining)
            last_start = clock()
            raw, seconds = generate_wav(text, key, model, track_voice, direction, post=post)
            elapsed += max(1.0, seconds + 0.12)
            if elapsed > 89:
                raise VoiceError("Gemini narration exceeds 90-second preview limit.")
            path = Path(folder) / f"{i}.wav"
            path.write_bytes(raw)
            dest = path.with_suffix(".mp3")
            try:
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-v", "error", "-i", str(path),
                        "-af", f"afade=t=in:d=0.015,afade=t=out:st={max(0.0, seconds - 0.025):.3f}:d=0.025",
                        "-ar", "24000", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "48k", str(dest),
                    ],
                    check=True, capture_output=True, timeout=30,
                )
            except (subprocess.SubprocessError, OSError):
                raise VoiceError("Voice conversion failed; no automatic regeneration.") from None
            data = dest.read_bytes()
            total_bytes += len(data)
            if total_bytes > MAX_AUDIO_BYTES:
                raise VoiceError("Gemini narration transfer exceeds size limit.")
            tracks.append({
                "text": text,
                "shot_id": shot_id,
                "voice": track_voice,
                "direction": direction,
                "duration": round(seconds, 3),
                "mp3": base64.b64encode(data).decode("ascii"),
                **({"segments": item["segments"]} if "segments" in item else {}),
            })
    return {
        "engine": "gemini-tts",
        "model": model,
        "voice": voice,
        "verified": True,
        "tracks": tracks,
    }


def verify_voice_selection(voice_bundle, network=False, env=None):
    """Return honest, auditable voice engine metadata; never mislabel fallback TTS."""
    env = os.environ if env is None else env
    gemini_requested = env.get("ENABLE_GEMINI_TTS", "").lower() == "true"
    if voice_bundle is not None:
        model = voice_bundle.get("model", "")
        voice = voice_bundle.get("voice", "")
        if model not in MODELS or voice not in VOICES:
            raise VoiceError("Voice bundle contains unverified Gemini model or voice.")
        return {
            "engine": "gemini-tts",
            "model": model,
            "voice": voice,
            "label": f"{model} ({voice})",
            "fallback": False,
        }
    if gemini_requested:
        raise VoiceError("Gemini TTS was explicitly enabled, refusing silent fallback to another voice engine.")
    if network:
        return {
            "engine": "edge-tts",
            "model": "edge-tts",
            "voice": "en-US-GuyNeural",
            "label": "edge-tts (en-US-GuyNeural)",
            "fallback": False,
        }
    return {
        "engine": "offline-local",
        "model": "espeak-ng/flite",
        "voice": "en-us (local draft preview)",
        "label": "Offline draft TTS (Flite/eSpeak NG — enable Gemini 3.8 Flash TTS for final narration)",
        "fallback": False,
    }
