"""GitHub Actions relay. Packages the Three.js studio into private Kaggle kernels.

Security rules:
- Zero prompt text or credentials in workflow dispatch inputs or public logs.
- Private Kaggle kernels only; never embed relay/Telegram/Gemini API secrets.
- No automatic retry after ambiguous external mutations.
- Production uses only offline KittenTTS; no speech-provider secrets or silent fallback.
"""
import base64
import hashlib
import gzip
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
    """Pack an explicit code-only allowlist; timestamps and ownership are reproducible."""
    root = Path(root)
    files = [root / "renderer.py", root / "src/styles.json", root / "runner/gemini_voice.py"]
    files += sorted(p for p in (root / "studio").rglob("*")
                    if p.is_file() and p.suffix in {".py", ".js", ".html", ".json"}
                    and "__pycache__" not in p.parts)
    files += [root / "studio/web/vendor/LICENSE"]
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for p in files:
            if not p.is_file() or p.is_symlink():
                raise StageFailure("Studio package file missing or not a regular file")
            data = p.read_bytes()
            info = tarfile.TarInfo(p.relative_to(root).as_posix())
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            tf.addfile(info, io.BytesIO(data))
    raw = gzip.compress(buf.getvalue(), mtime=0)
    return {"tar_gz": raw, "b64": base64.b64encode(raw).decode("ascii"),
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def rendering_options():
    engine = os.getenv("RENDER_ENGINE") or "studio"
    quality = os.getenv("RENDER_QUALITY") or "draft"
    if engine not in {"studio", "legacy"} or quality not in {"draft", "final"}:
        raise StageFailure("Invalid RENDER_ENGINE or RENDER_QUALITY repository variable")
    if engine == "legacy" and quality == "final":
        raise StageFailure("Final quality is supported only by the studio engine")
    return engine, quality


def runtime_dataset_setting(engine):
    ref = os.getenv("KAGGLE_RUNTIME_DATASET", "") if engine == "studio" else ""
    if ref and not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+", ref):
        raise StageFailure("Invalid KAGGLE_RUNTIME_DATASET; expected owner/dataset-slug")
    return ref


def pack_json(value):
    return base64.b64encode(gzip.compress(
        json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0
    )).decode("ascii")


def make_kernel(job, folder, owner, model_dataset="", model_path="", network=False, voice_bundle=None, shot_plan=None, engine="studio", width=None, height=None, fps=None, kitten_dataset="", kitten_voice=""):
    """Generate a private, self-contained Kaggle kernel script with data-only payload."""
    if not ID.fullmatch(job["id"]) or not re.fullmatch(r"[A-Za-z0-9_-]+", owner):
        raise StageFailure("Invalid job or Kaggle owner")
    if job["kind"] == "idea" and (not model_dataset or not model_path.startswith("/kaggle/input/")):
        raise StageFailure("Idea mode needs KAGGLE_MODEL_DATASET and KAGGLE_MODEL_PATH.")
    if kitten_dataset:
        from studio.kitten_voice import ALIASES
        if (engine != "studio" or network or voice_bundle is not None
                or not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+", kitten_dataset)
                or kitten_voice not in ALIASES.values()):
            raise StageFailure("Invalid offline KittenTTS configuration")
    if voice_bundle is not None and network:
        raise StageFailure("Conflicting voice engines")
    slug = "cloud-video-" + job["id"]

    use_gpu = os.environ.get("KAGGLE_GPU") == "true"
    safe_job = {k: job[k] for k in ("id", "style", "kind", "prompt", "profile")}
    payload = base64.b64encode(json.dumps(safe_job, ensure_ascii=False).encode("utf-8")).decode("ascii")
    voice_b64 = base64.b64encode(json.dumps(voice_bundle, ensure_ascii=False).encode("utf-8")).decode("ascii") if voice_bundle is not None else ""

    if engine not in {"studio", "legacy"}:
        raise StageFailure("Invalid render engine")
    draft_mode = (os.environ.get("RENDER_QUALITY") or "draft") == "draft"
    runtime_dataset = runtime_dataset_setting(engine)
    from studio.audio.pacing import parse_speed
    try:
        speed = parse_speed(os.getenv("NARRATION_SPEED"))
    except ValueError:
        raise StageFailure("NARRATION_SPEED must be between 1.0 and 1.9") from None
    media_dataset = os.getenv("KAGGLE_MEDIA_DATASET", "") if engine == "studio" else ""
    if media_dataset and not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+", media_dataset):
        raise StageFailure("Invalid KAGGLE_MEDIA_DATASET; expected owner/dataset-slug")
    install_browser = not runtime_dataset and os.getenv("KAGGLE_INSTALL_BROWSER", "").lower() == "true"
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
            "import base64, gzip, hashlib, io, json, os, shutil, subprocess, sys, tarfile, tempfile\n"
            "from pathlib import Path\n"
            "WORK = Path('/kaggle/working')\n"
            "STUDIO_ROOT = Path(tempfile.mkdtemp(prefix='studio_pkg_'))\n"
            f"BUNDLE_B64 = {repr(bundle['b64'])}\n"
            "raw = base64.b64decode(BUNDLE_B64)\n"
            f"assert hashlib.sha256(raw).hexdigest() == {bundle['sha256']!r}\n"
            "with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as tf:\n"
            "    tf.extractall(STUDIO_ROOT, filter='data')\n"
            "sys.path.insert(0, str(STUDIO_ROOT))\n"
            "if not (STUDIO_ROOT / 'runner' / '__init__.py').exists():\n"
            "    (STUDIO_ROOT / 'runner' / '__init__.py').write_text('')\n"

            "from studio.bootstrap import ensure_runtime\n"
            "from studio.runtime_pack import RuntimeSetupError\n"
            "try:\n"
            f"    ensure_runtime(allow_install={install_browser!r}, network_voice={network!r}, runtime_dataset={runtime_dataset!r})\n"
            "except RuntimeSetupError as exc:\n"
            "    (WORK / 'runtime_error.json').write_text(json.dumps({'error':str(exc)}))\n"
            "    raise RuntimeError(str(exc)) from None\n"
            "except Exception:\n"
            "    (WORK / 'runtime_error.json').write_text(json.dumps({'error':'Studio browser/dependency unavailable. Set KAGGLE_INSTALL_BROWSER=true or provide an installed Chromium + Playwright runtime.'}))\n"
            "    raise RuntimeError('Studio browser/dependency unavailable; check runtime setup.') from None\n"
            "def unpack(value): return json.loads(gzip.decompress(base64.b64decode(value)))\n"
            f"JOB = unpack({pack_json(safe_job)!r})\n"
            f"VOICE = unpack({pack_json(voice_bundle)!r})\n"
            f"PLAN = unpack({pack_json(shot_plan)!r})\n"
            f"if JOB['kind'] == 'idea':\n"
            "    from renderer import generate_idea\n"
            f"    JOB = {{**JOB, 'kind': 'script', 'prompt': generate_idea(JOB, {model_path!r})}}\n"
            "KITTEN = None\n"
            + (f"from studio.kitten_voice import PortableKittenSpeech, find_voice_pack, install_voice_pack\n"
               f"KITTEN = PortableKittenSpeech(install_voice_pack(find_voice_pack({kitten_dataset!r})), {kitten_voice!r})\n" if kitten_dataset else "")
            + "from studio.pipeline import render_studio_job\n"
            + "from studio.media import find_media\n"
            + (f"MEDIA = find_media({media_dataset!r})\n" if media_dataset else "MEDIA = None\n")
            + f"report = render_studio_job(JOB, WORK, shot_plan=PLAN, width={out_w}, height={out_h}, fps={out_fps}, "
            f"voice_bundle=VOICE, network={network!r}, use_gpu={use_gpu!r}, save_keyframes=False, kitten_voice=KITTEN, "
            f"narration_speed={speed!r}, media_dir=MEDIA, env={{'ENABLE_GEMINI_TTS': {str(voice_bundle is not None).lower()!r}}})\n"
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
        "enable_internet": bool(network or (engine == "studio" and install_browser)),
        "dataset_sources": list(dict.fromkeys(v for v in (model_dataset, runtime_dataset, kitten_dataset, media_dataset) if v)),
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
    from studio.kitten_voice import MODEL_ID, select_voice

    engine, quality = rendering_options()
    runtime_dataset_setting(engine)
    if engine != "studio":
        raise StageFailure("KittenTTS requires RENDER_ENGINE=studio.")
    kitten_dataset = setting("KAGGLE_KITTEN_DATASET")
    if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+", kitten_dataset):
        raise StageFailure("Invalid KAGGLE_KITTEN_DATASET; expected owner/dataset-slug")
    try:
        voice_name, narration = select_voice(job["prompt"], os.getenv("KITTEN_TTS_VOICE") or "Danny")
    except ValueError as exc:
        raise StageFailure(str(exc)) from None
    job = {**job, "prompt": narration}
    try:
        shot_plan = direct_job(job, target_fps=24 if quality == "draft" else 30) if engine == "studio" and job["kind"] != "idea" else None
    except ValueError:
        raise StageFailure("Script cannot fit the safe shot plan. Shorten it or split it into scenes.") from None
    # Production narration is performed entirely on Kaggle by KittenTTS.
    # Do not call Gemini/Edge or forward any voice provider key.
    voice_bundle = None
    network = False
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
        kitten_dataset=kitten_dataset, kitten_voice=voice_name,
    )
    api = KaggleApi()
    api.authenticate()
    # No repeat pushes after ambiguous submission: each approved job has one private kernel.
    result = api.kernels_push(str(folder), timeout="3600")
    if result is None or result.error:
        raise StageFailure("Kaggle rejected kernel submission")
    # The URL and version can identify the private notebook without reading its
    # content; never log unvalidated provider response text.
    url = str(getattr(result, "url", "") or "")
    if url and re.fullmatch(r"https://www\.kaggle\.com/code/[A-Za-z0-9_-]+/cloud-video-[a-f0-9]{12}", url):
        if not url.endswith("/" + kernel):
            raise StageFailure("Kaggle returned an unexpected notebook URL; inspect your private account")

    deadline = time.monotonic() + 65 * 60
    while time.monotonic() < deadline:
        status = api.kernels_status(kernel)
        state = str(status.status).lower().split(".")[-1]
        if state in ("complete", "completed"):
            break
        if state in ("error", "failed", "cancelled", "canceled", "cancel_acknowledged"):
            # Only relay known non-sensitive categories; never print raw provider
            # failure messages, notebook source, or private execution logs.
            reason = str(getattr(status, "failure_message", "") or "").lower()
            if any(x in reason for x in ("failed to resolve", "name resolution", "dependency download failed")):
                raise StageFailure("Kaggle dependency download failed; attach the offline runtime pack")
            from runner.kaggle_diagnostics import diagnose
            raise StageFailure(diagnose(api, kernel))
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
    video, report = verify(out, job["id"])
    if report.get("profile") != job["style"]:
        raise StageFailure("Returned video style differs from the approved style")
    if engine == "studio":
        expected_res = (720, 1280, 24) if quality == "draft" else (1080, 1920, 30)
        if tuple(report.get(k) for k in ("width","height","fps")) != expected_res:
            raise StageFailure("Returned video quality differs from the configured quality")
        if report.get("voice_engine") != "kitten-tts" or report.get("voice_fallback") is not False:
            raise StageFailure("Returned voice engine did not match the approved configuration")
        if (report.get("voice_model"), report.get("voice_name")) != (MODEL_ID, voice_name):
            raise StageFailure("Returned KittenTTS model or voice did not match")
        from studio.audio.pacing import parse_speed
        if report.get("narration_speed") != parse_speed(os.getenv("NARRATION_SPEED")):
            raise StageFailure("Returned narration pace did not match the configured speed")
        if report.get("console_errors") or report.get("av_sync_delta_ms", 999) > 100:
            raise StageFailure("Studio render failed technical QA")
    return video, report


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
                f"Voice: {voice_label} • {qa.get('narration_speed', 1.0):g}×\n"
                f"SFX cues: {qa.get('sfx_cue_count', 0)} • Sync Δ: {qa.get('av_sync_delta_ms', 0)}ms"
            )

            with video.open("rb") as f:
                telegram(
                    "sendVideo",
                    data={"chat_id": owner, "caption": caption[:1024], "supports_streaming": "true"},
                    files={"video": ("video.mp4", f, "video/mp4")},
                )
            state = "delivered"
            detail = f"Delivered {tier} ({voice_label})."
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
        if state not in {"needs_review", "delivered"}:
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
