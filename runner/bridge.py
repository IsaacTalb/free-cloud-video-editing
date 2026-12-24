"""GitHub Actions relay. Packages the Three.js studio into private Kaggle kernels.

Security rules:
- Zero prompt text or credentials in workflow dispatch inputs or public logs.
- Private Kaggle kernels only; never embed relay/Telegram/Gemini API secrets.
- No automatic retry after ambiguous external mutations.
- No silent fallback from Gemini 3.8 Flash TTS when explicitly enabled.
"""
import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
ID = re.compile(r"^[0-9a-f]{12}$")


class StageFailure(Exception):
    pass


def setting(key):
    value = os.environ.get(key, "")
    if not value:
        raise StageFailure("Missing " + key)
    return value


def worker(path, body):
    origin = setting("WORKER_URL").rstrip("/")
    if not origin.startswith("https://"):
        raise StageFailure("Worker HTTPS URL required")
    r = requests.post(
        origin + path,
        json=body,
        headers={"Authorization": "Bearer " + setting("RUNNER_SECRET")},
        timeout=30,
        allow_redirects=False,
    )
    if r.status_code != 200:
        raise StageFailure("Worker request failed")
    return r.json()


def telegram(method, **kwargs):
    # No retries: an ambiguous response could mean Telegram already sent the message.
    r = requests.post(
        "https://api.telegram.org/bot" + setting("TELEGRAM_BOT_TOKEN") + "/" + method,
        timeout=(15, 180),
        allow_redirects=False,
        **kwargs,
    )
    if r.status_code != 200 or not r.json().get("ok"):
        raise StageFailure("Telegram send failed")


def build_studio_bundle(root=ROOT):
    """Deterministically pack studio/, src/styles.json, and runner/gemini_voice.py into tar.gz."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        targets = [root / "studio", root / "src" / "styles.json", root / "runner" / "gemini_voice.py"]
        for base in targets:
            if not base.exists():
                continue
            if base.is_file():
                info = tf.gettarinfo(str(base), arcname=str(base.relative_to(root)))
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                with base.open("rb") as fh:
                    tf.addfile(info, fh)
            else:
                for p in sorted(base.rglob("*")):
                    if not p.is_file() or "__pycache__" in p.parts or p.name.endswith(".pyc"):
                        continue
                    info = tf.gettarinfo(str(p), arcname=str(p.relative_to(root)))
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    with p.open("rb") as fh:
                        tf.addfile(info, fh)
    raw = buf.getvalue()
    return {
        "tar_gz": raw,
        "b64": base64.b64encode(raw).decode("ascii"),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def make_kernel(job, folder, owner, model_dataset="", model_path="", network=False, voice_bundle=None, shot_plan=None, engine="studio", width=None, height=None, fps=None):
    """Generate a private, self-contained Kaggle kernel script with data-only payload."""
    if not ID.fullmatch(job["id"]) or not re.fullmatch(r"[A-Za-z0-9_-]+", owner):
        raise StageFailure("Invalid job or Kaggle owner")
    if job["kind"] == "idea" and (not model_dataset or not model_path.startswith("/kaggle/input/")):
        raise StageFailure("Idea mode needs KAGGLE_MODEL_DATASET and KAGGLE_MODEL_PATH.")
    if voice_bundle is not None and network:
        raise StageFailure("Conflicting voice engines")
    slug = "cloud-video-" + job["id"]

    use_gpu = os.environ.get("KAGGLE_GPU") == "true"
    safe_job = {k: job[k] for k in ("id", "style", "kind", "prompt", "profile")}
    payload = base64.b64encode(json.dumps(safe_job, ensure_ascii=False).encode("utf-8")).decode("ascii")
    voice_b64 = base64.b64encode(json.dumps(voice_bundle, ensure_ascii=False).encode("utf-8")).decode("ascii") if voice_bundle is not None else ""
    plan_b64 = base64.b64encode(json.dumps(shot_plan, ensure_ascii=False).encode("utf-8")).decode("ascii") if shot_plan is not None else ""

    draft_mode = os.environ.get("RENDER_QUALITY", "draft").lower() == "draft"
    out_w = width or (720 if draft_mode else 1080)
    out_h = height or (1280 if draft_mode else 1920)
    out_fps = fps or (24 if draft_mode else 30)

    if engine == "legacy":
        code = (ROOT / "renderer.py").read_text(encoding="utf-8")
        code = code[:code.index('if __name__=="__main__":')]
        code += "\nimport base64\nJOB=json.loads(base64.b64decode(" + repr(payload) + "))\n"
        if network:
            code += "import importlib.util, sys\nif importlib.util.find_spec('edge_tts') is None:\n    subprocess.run([sys.executable,'-m','pip','install','edge-tts==7.4.2'],check=True,stdout=subprocess.DEVNULL)\n"
        if voice_bundle is not None:
            code += "VOICE=json.loads(base64.b64decode(" + repr(voice_b64) + "))\n"
        else:
            code += "VOICE=None\n"
        code += "render(JOB,Path('/kaggle/working'),model_path=" + repr(model_path) + ",network=" + repr(network) + ",voice_bundle=VOICE)\n"
    else:
        bundle = build_studio_bundle(ROOT)
        code = (
            '"""Private self-contained Kaggle Three.js studio render kernel. Data-only payload."""\n'
            "import base64, io, json, shutil, subprocess, sys, tarfile\n"
            "from pathlib import Path\n"
            "WORK = Path('/kaggle/working')\n"
            "STUDIO_ROOT = Path('/tmp/studio_pkg')\n"
            "if STUDIO_ROOT.exists(): shutil.rmtree(STUDIO_ROOT)\n"
            "STUDIO_ROOT.mkdir(parents=True, exist_ok=True)\n"
            f"BUNDLE_B64 = {repr(bundle['b64'])}\n"
            "with tarfile.open(fileobj=io.BytesIO(base64.b64decode(BUNDLE_B64)), mode='r:gz') as tf:\n"
            "    tf.extractall(STUDIO_ROOT, filter='data')\n"
            "sys.path.insert(0, str(STUDIO_ROOT))\n"
            "if not (STUDIO_ROOT / 'runner' / '__init__.py').exists():\n"
            "    (STUDIO_ROOT / 'runner' / '__init__.py').write_text('')\n"
            "if not (STUDIO_ROOT / 'renderer.py').exists():\n"
            "    (STUDIO_ROOT / 'renderer.py').write_text('def split_beats(t,k): return [t]\\n')\n"
            f"JOB = json.loads(base64.b64decode({repr(payload)}))\n"
            f"VOICE = json.loads(base64.b64decode({repr(voice_b64)})) if {repr(bool(voice_b64))} else None\n"
            f"PLAN = json.loads(base64.b64decode({repr(plan_b64)})) if {repr(bool(plan_b64))} else None\n"
            "from studio.pipeline import render_studio_job\n"
            f"report = render_studio_job(JOB, WORK, shot_plan=PLAN, width={out_w}, height={out_h}, fps={out_fps}, "
            f"voice_bundle=VOICE, network={repr(network)}, use_gpu={repr(use_gpu)}, save_keyframes=False)\n"
            "print('RENDER_OK', report['profile'], report['tier'], report['duration'], report['bytes'])\n"
        )

    if len(code.encode("utf-8")) > 1_000_000:
        raise StageFailure("Private notebook source exceeds Kaggle 1MB transfer limit")
    (folder / "render.py").write_text(code, encoding="utf-8")
    meta = {
        "id": owner + "/" + slug,
        "title": "Cloud Video " + job["id"],
        "code_file": "render.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": bool(use_gpu),
        "enable_internet": bool(network),
        "dataset_sources": [model_dataset] if model_dataset else [],
        "competition_sources": [],
        "kernel_sources": [],
    }
    (folder / "kernel-metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    return meta["id"]


def verify(out, job_id):
    file = out / "video.mp4"
    qa = out / "qa.json"
    if not file.is_file() or not qa.is_file():
        raise StageFailure("Kaggle did not return a video and QA report")
    report = json.loads(qa.read_text(encoding="utf-8"))
    if (
        report.get("job_id") != job_id
        or report.get("verified_decode") is not True
        or report.get("bytes") != file.stat().st_size
        or not 0 < file.stat().st_size < 49_000_000
    ):
        raise StageFailure("Kaggle output validation failed")
    expected_w = int(report.get("width", 720))
    expected_h = int(report.get("height", 1280))
    checking = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(file)],
        capture_output=True, timeout=45, check=True,
    )
    streams = json.loads(checking.stdout)["streams"]
    if (
        not any(s["codec_name"] == "h264" and int(s["width"]) == expected_w and int(s["height"]) == expected_h for s in streams)
        or not any(s["codec_name"] == "aac" for s in streams)
    ):
        raise StageFailure("Unexpected MP4 streams")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(file), "-f", "null", "-"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180, check=True,
    )
    return file, report


def refresh_profile(job):
    profiles = json.loads((ROOT / "src/styles.json").read_text(encoding="utf-8"))
    if job.get("style") not in profiles:
        raise StageFailure("The approved style is no longer available.")
    return {**job, "profile": profiles[job["style"]]}


def kaggle_render(job, folder, out):
    job = refresh_profile(job)
    from kaggle.api.kaggle_api_extended import KaggleApi
    owner = setting("KAGGLE_OWNER")
    from studio.director import direct_job
    from runner.gemini_voice import prepare_tracks, VoiceError

    shot_plan = direct_job(job) if job["kind"] != "idea" else None
    try:
        voice_bundle = prepare_tracks(job, shot_plan=shot_plan)
    except VoiceError as exc:
        raise StageFailure(str(exc)) from None
    network = voice_bundle is None and os.getenv("ENABLE_NETWORK_TTS", "false") == "true"
    engine = os.getenv("RENDER_ENGINE", "studio")
    kernel = make_kernel(
        job,
        folder,
        owner,
        os.getenv("KAGGLE_MODEL_DATASET", "") if job["kind"] == "idea" else "",
        os.getenv("KAGGLE_MODEL_PATH", "") if job["kind"] == "idea" else "",
        network,
        voice_bundle,
        shot_plan=shot_plan,
        engine=engine,
    )
    api = KaggleApi()
    api.authenticate()
    # No repeat pushes after ambiguous submission: each approved job has one private kernel.
    result = api.kernels_push(str(folder), timeout="3600")
    if result is None or result.error:
        raise StageFailure("Kaggle rejected kernel submission")
    deadline = time.monotonic() + 65 * 60
    while time.monotonic() < deadline:
        state = str(api.kernels_status(kernel).status).lower().split(".")[-1]
        if state in ("complete", "completed"):
            break
        if state in ("error", "failed", "cancelled", "canceled", "cancel_acknowledged"):
            raise StageFailure("Kaggle run failed; inspect its private notebook")
        time.sleep(30)
    else:
        raise StageFailure("Kaggle timed out; inspect its private notebook")
    api.kernels_output(
        kernel,
        str(out),
        file_pattern=r"^(video\.mp4|qa\.json|contact_sheet\.jpg|audio_cue_sheet\.json)$",
        force=False,
        quiet=True,
    )
    return verify(out, job["id"])


def process(job_id):
    if not ID.fullmatch(job_id):
        raise StageFailure("Invalid job ID")
    setting("KAGGLE_OWNER")
    setting("KAGGLE_API_TOKEN")
    setting("TELEGRAM_BOT_TOKEN")
    owner = setting("TELEGRAM_OWNER_ID")
    if not owner.isdigit():
        raise StageFailure("Invalid Telegram owner")
    job = worker("/runner/claim", {"id": job_id}).get("job")
    if not job:
        return
    state = "failed"
    detail = "Render failed; inspect the private Kaggle notebook."
    try:
        with tempfile.TemporaryDirectory(prefix="cloud-job-") as tmp:
            folder = Path(tmp) / "kernel"
            folder.mkdir()
            out = Path(tmp) / "out"
            out.mkdir()
            video, qa = kaggle_render(job, folder, out)
            state = "needs_review"
            detail = "Delivery outcome uncertain; do not rerender automatically."
            tier = qa.get("tier", "preview")
            voice_label = qa.get("voice", "voice")
            res = f"{qa.get('width', 720)}x{qa.get('height', 1280)}@{qa.get('fps', 24)}fps"
            caption = (
                f"{job_id} • {tier} • {qa['duration']:.1f}s • {res}\n"
                f"Voice: {voice_label}\n"
                f"SFX cues: {qa.get('sfx_cue_count', 0)} • Sync Δ: {qa.get('av_sync_delta_ms', 0)}ms"
            )
            with video.open("rb") as f:
                telegram(
                    "sendVideo",
                    data={"chat_id": owner, "caption": caption[:1024], "supports_streaming": "true"},
                    files={"video": ("video.mp4", f, "video/mp4")},
                )
            sheet = out / "contact_sheet.jpg"
            if sheet.is_file():
                with sheet.open("rb") as sf:
                    telegram(
                        "sendPhoto",
                        data={"chat_id": owner, "caption": f"{job_id} contact sheet ({qa.get('shots', 0)} shots)"},
                        files={"photo": ("contact_sheet.jpg", sf, "image/jpeg")},
                    )
            state = "delivered"
            detail = f"Delivered {tier} ({voice_label})."
    except StageFailure as e:
        if state != "needs_review":
            detail = str(e)
    except Exception:
        pass
    finally:
        worker("/runner/finish", {"id": job_id, "token": job["run_token"], "state": state, "detail": detail[:160]})
    if state != "delivered":
        try:
            telegram("sendMessage", json={"chat_id": owner, "text": job_id + ": " + detail})
        except Exception:
            pass
        raise StageFailure("Job not delivered; consult private Telegram /status")


if __name__ == "__main__":
    try:
        process(sys.argv[1])
    except Exception:
        print("Video job stopped. Check private /status and service credentials.", file=sys.stderr)
        sys.exit(1)
