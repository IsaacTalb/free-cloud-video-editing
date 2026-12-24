"""Opt-in Gemini speech on the GitHub runner. Only compressed audio reaches Kaggle."""
import base64
import io
import os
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
MAX_AUDIO_BYTES = 480_000

class VoiceError(Exception):
    """Sanitized error, suitable for the private job status."""

def generate_wav(text, key, model, voice, style, post=requests.post):
    body = {
        "model": model,
        "input": [{"type":"user_input","content":[{"type":"text","text":text,
                  "annotations":[{"type":"speech_metadata","style":style}]}]}],
        "response_format": {"type":"audio","mime_type":"audio/wav"},
        "generation_config":{"speech_config":[{"voice":voice}]},
        "store":False,
    }
    try:
        answer=post(ENDPOINT,headers={"x-goog-api-key":key,"Content-Type":"application/json"},json=body,
                    timeout=(15,90),allow_redirects=False)
    except requests.RequestException:
        raise VoiceError("Gemini TTS request outcome uncertain; not retried.") from None
    if answer.status_code!=200:
        reason={400:"invalid voice/model request",401:"invalid API key",403:"API access denied",429:"quota or rate limit reached"}.get(answer.status_code,"service error")
        raise VoiceError("Gemini TTS: "+reason+"; not retried.")
    try:
        result=answer.json()
        if result.get("status")!="completed":raise ValueError()
        blocks=[b for step in result["steps"] if step.get("type")=="model_output"
                for b in step.get("content",[]) if b.get("type")=="audio"]
        if len(blocks)!=1 or blocks[0].get("mime_type")!="audio/wav":raise ValueError()
        encoded=blocks[0]["data"]
        if len(encoded)>2_000_000:raise ValueError()
        raw=base64.b64decode(encoded,validate=True)
        with wave.open(io.BytesIO(raw),"rb") as stream:
            if (stream.getnchannels(),stream.getsampwidth(),stream.getframerate())!=(1,2,24000):raise ValueError()
            seconds=stream.getnframes()/stream.getframerate()
            if not .15<=seconds<=20:raise ValueError()
            samples=stream.readframes(stream.getnframes())
            if not any(samples):raise ValueError()
        return raw,seconds
    except (ValueError,KeyError,TypeError,AttributeError,EOFError,wave.Error):
        raise VoiceError("Gemini TTS returned invalid or excessive audio; not retried.") from None

def prepare_tracks(job, env=None, post=requests.post):
    env=os.environ if env is None else env
    if env.get("ENABLE_GEMINI_TTS","").lower()!="true":return None
    if job["kind"]=="idea":
        raise VoiceError("Gemini voice currently needs a script or scene dialogue; draft the idea as a script first.")
    key=env.get("GEMINI_API_KEY","")
    model=env.get("GEMINI_TTS_MODEL") or "gemini-3.8-flash-tts"
    voice=env.get("GEMINI_TTS_VOICE") or "Charon"
    try:cap=int(env.get("GEMINI_TTS_MAX_REQUESTS") or "12")
    except ValueError:raise VoiceError("GEMINI_TTS_MAX_REQUESTS must be an integer from 1 to 16.") from None
    if not key:raise VoiceError("Missing GEMINI_API_KEY repository secret.")
    if model not in MODELS or voice not in VOICES or not 1<=cap<=MAX_REQUESTS:
        raise VoiceError("Invalid Gemini TTS model, voice or request limit.")
    try:beats=split_beats(job["prompt"],job["kind"])
    except RuntimeError:raise VoiceError("Script exceeds the storyboard beat limit.") from None
    if len(beats)>cap:raise VoiceError(f"Voice request limit: {len(beats)} beats exceeds {cap}. Shorten script or raise cap to 16.")
    # The user can approve a job only once. Do not retry an API request that might have incurred usage.
    mood="Dry studio narration, brisk and articulate, deadpan comedic timing." if job["style"] in {"paint","deadpan","hybrid","blocky"} else "Clean, dry documentary narration, natural and engaging, crisp articulation."
    tracks=[]; elapsed=0.; total_bytes=0
    with tempfile.TemporaryDirectory(prefix="gemini-voice-") as folder:
        for i,beat in enumerate(beats):
            raw,seconds=generate_wav(beat,key,model,voice,mood,post=post)
            elapsed+=max(1,seconds+.12)
            if elapsed>89:raise VoiceError("Gemini narration exceeds 90-second preview limit.")
            path=Path(folder)/f"{i}.wav";path.write_bytes(raw)
            dest=path.with_suffix(".mp3")
            try:
                # Use a small loss-limited transfer format; renderer decodes before mixing.
                subprocess.run(["ffmpeg","-y","-v","error","-i",str(path),"-af","afade=t=in:d=0.015,afade=t=out:st=%.3f:d=0.025"%max(0,seconds-.025),"-ar","24000","-ac","1","-c:a","libmp3lame","-b:a","40k",str(dest)],
                               check=True,capture_output=True,timeout=30)
            except (subprocess.SubprocessError,OSError):
                raise VoiceError("Voice conversion failed; no automatic regeneration.") from None
            data=dest.read_bytes();total_bytes+=len(data)
            if total_bytes>MAX_AUDIO_BYTES:raise VoiceError("Gemini narration transfer exceeds size limit.")
            tracks.append({"text":beat,"mp3":base64.b64encode(data).decode("ascii")})
    return {"model":model,"voice":voice,"tracks":tracks}
