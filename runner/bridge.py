"""GitHub Actions relay. No prompt or credentials are included in dispatch payload/logs."""
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
ID=re.compile(r"^[0-9a-f]{12}$")
class StageFailure(Exception):pass

def setting(key):
    value=os.environ.get(key,"")
    if not value:raise StageFailure("Missing "+key)
    return value

def worker(path,body):
    origin=setting("WORKER_URL").rstrip("/")
    if not origin.startswith("https://"):raise StageFailure("Worker HTTPS URL required")
    r=requests.post(origin+path,json=body,headers={"Authorization":"Bearer "+setting("RUNNER_SECRET")},timeout=30,allow_redirects=False)
    if r.status_code!=200:raise StageFailure("Worker request failed")
    return r.json()

def telegram(method,**kwargs):
    # No retries: an ambiguous response could mean Telegram already sent the message.
    r=requests.post("https://api.telegram.org/bot"+setting("TELEGRAM_BOT_TOKEN")+"/"+method,timeout=(15,180),allow_redirects=False,**kwargs)
    if r.status_code!=200 or not r.json().get("ok"):raise StageFailure("Telegram send failed")

def make_kernel(job,folder,owner,model_dataset="",model_path="",network=False,voice_bundle=None):
    if not ID.fullmatch(job["id"]) or not re.fullmatch(r"[A-Za-z0-9_-]+",owner):raise StageFailure("Invalid job or Kaggle owner")
    if job["kind"]=="idea" and (not model_dataset or not model_path.startswith("/kaggle/input/")):
        raise StageFailure("Idea mode needs KAGGLE_MODEL_DATASET and KAGGLE_MODEL_PATH.")
    slug="cloud-video-"+job["id"]
    # Store prompt as encoded data, never executable Python or a shell command.
    payload=base64.b64encode(json.dumps({k:job[k] for k in ("id","style","kind","prompt","profile")},ensure_ascii=False).encode()).decode()
    if voice_bundle is not None and network:raise StageFailure("Conflicting voice engines")
    code=(ROOT/"renderer.py").read_text()
    code=code[:code.index('if __name__=="__main__":')]
    code+="\nimport base64\nJOB=json.loads(base64.b64decode("+repr(payload)+"))\n"
    if network:
        code+="import importlib.util, sys\nif importlib.util.find_spec('edge_tts') is None:\n    subprocess.run([sys.executable,'-m','pip','install','edge-tts==7.4.2'],check=True,stdout=subprocess.DEVNULL)\n"
    if voice_bundle is not None:
        encoded=base64.b64encode(json.dumps(voice_bundle,ensure_ascii=False).encode()).decode()
        code+="VOICE=json.loads(base64.b64decode("+repr(encoded)+"))\n"
    else:code+="VOICE=None\n"
    code+="render(JOB,Path('/kaggle/working'),model_path="+repr(model_path)+",network="+repr(network)+",voice_bundle=VOICE)\n"
    if len(code.encode("utf-8"))>1_000_000:raise StageFailure("Private notebook source exceeds transfer limit")
    (folder/"render.py").write_text(code,encoding="utf-8")
    meta={"id":owner+"/"+slug,"title":"Cloud Video "+job["id"],"code_file":"render.py","language":"python","kernel_type":"script","is_private":True,"enable_gpu":job["kind"]=="idea" and os.environ.get("KAGGLE_GPU")=="true","enable_internet":network,"dataset_sources":[model_dataset] if model_dataset else [],"competition_sources":[],"kernel_sources":[]}
    (folder/"kernel-metadata.json").write_text(json.dumps(meta))
    return meta["id"]

def verify(out,job_id):
    file=out/"video.mp4"; qa=out/"qa.json"
    if not file.is_file() or not qa.is_file():raise StageFailure("Kaggle did not return a video and QA report")
    report=json.loads(qa.read_text())
    if report.get("job_id")!=job_id or report.get("verified_decode") is not True or report.get("bytes")!=file.stat().st_size or not 0<file.stat().st_size<49_000_000:
        raise StageFailure("Kaggle output validation failed")
    checking=subprocess.run(["ffprobe","-v","error","-show_streams","-of","json",str(file)],capture_output=True,timeout=45,check=True)
    streams=json.loads(checking.stdout)["streams"]
    if not any(s["codec_name"]=="h264" and s["width"]==720 and s["height"]==1280 for s in streams) or not any(s["codec_name"]=="aac" for s in streams):
        raise StageFailure("Unexpected MP4 streams")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(file),"-f","null","-"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=180,check=True)
    return file,report

def refresh_profile(job):
    # Keep the approved style ID; take only the latest original renderer profile
    # from the trusted checkout. A new renderer release needs no Worker redeploy.
    profiles=json.loads((ROOT/"src/styles.json").read_text())
    if job.get("style") not in profiles:raise StageFailure("The approved style is no longer available.")
    return {**job,"profile":profiles[job["style"]]}

def kaggle_render(job,folder,out):
    job=refresh_profile(job)
    from kaggle.api.kaggle_api_extended import KaggleApi
    owner=setting("KAGGLE_OWNER")
    from runner.gemini_voice import prepare_tracks, VoiceError
    try:voice_bundle=prepare_tracks(job)
    except VoiceError as exc:raise StageFailure(str(exc)) from None
    network=voice_bundle is None and os.getenv("ENABLE_NETWORK_TTS","false")=="true"
    kernel=make_kernel(job,folder,owner,os.getenv("KAGGLE_MODEL_DATASET","") if job["kind"]=="idea" else "",os.getenv("KAGGLE_MODEL_PATH","") if job["kind"]=="idea" else "",network,voice_bundle)
    api=KaggleApi();api.authenticate()
    # No repeat pushes after ambiguous submission: each approved job has one private kernel.
    result=api.kernels_push(str(folder),timeout="3600")
    if result is None or result.error:raise StageFailure("Kaggle rejected kernel submission")
    # Unique kernel per job; do not reuse a shared notebook slug.
    deadline=time.monotonic()+65*60
    while time.monotonic()<deadline:
        state=str(api.kernels_status(kernel).status).lower().split(".")[-1]
        if state in ("complete","completed"):break
        if state in ("error","failed","cancelled","canceled","cancel_acknowledged"):raise StageFailure("Kaggle run failed; inspect its private notebook")
        time.sleep(30)
    else:raise StageFailure("Kaggle timed out; inspect its private notebook")
    api.kernels_output(kernel,str(out),file_pattern=r"^(video\.mp4|qa\.json)$",force=False,quiet=True)
    return verify(out,job["id"])

def process(job_id):
    if not ID.fullmatch(job_id):raise StageFailure("Invalid job ID")
    # Check secrets before claiming, so a missing credential doesn't strand a job.
    setting("KAGGLE_OWNER");setting("KAGGLE_API_TOKEN");setting("TELEGRAM_BOT_TOKEN");owner=setting("TELEGRAM_OWNER_ID")
    if not owner.isdigit():raise StageFailure("Invalid Telegram owner")
    job=worker("/runner/claim",{"id":job_id}).get("job")
    if not job:return
    state="failed";detail="Render failed; inspect the private Kaggle notebook."
    try:
        with tempfile.TemporaryDirectory(prefix="cloud-job-") as tmp:
            folder=Path(tmp)/"kernel";folder.mkdir()
            out=Path(tmp)/"out";out.mkdir()
            video,qa=kaggle_render(job,folder,out)
            # Upload existing verified MP4 to the single configured owner.
            state="needs_review";detail="Delivery outcome uncertain; do not rerender automatically."
            with video.open("rb") as f:
                telegram("sendVideo",data={"chat_id":owner,"caption":f"Storyboard preview {job_id} • {qa['duration']:.1f}s • phrase captions • {qa.get('voice','voice')}", "supports_streaming":"true"},files={"video":("video.mp4",f,"video/mp4")})
            state="delivered";detail="Verified storyboard preview sent to Telegram."
    except StageFailure as e:
        if state!="needs_review":detail=str(e)
    except Exception:
        # Do not expose API exceptions, URL tokens, personal scripts or tracebacks in public Actions logs.
        pass
    finally:
        worker("/runner/finish",{"id":job_id,"token":job["run_token"],"state":state,"detail":detail[:160]})
    if state!="delivered":
        try:telegram("sendMessage",json={"chat_id":owner,"text":job_id+": "+detail})
        except Exception:pass
        raise StageFailure("Job not delivered; consult private Telegram /status")
if __name__=="__main__":
    try:process(sys.argv[1])
    except Exception:
        print("Video job stopped. Check private /status and service credentials.",file=sys.stderr)
        sys.exit(1)
