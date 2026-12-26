"""Optional owner-provided offline SFX and short visual reaction cards.
No network fetches, no music extraction, no arbitrary command or file paths.
"""
from __future__ import annotations
import hashlib
import json
import re
import subprocess
from pathlib import Path
from studio.runtime_pack import DATASET, RuntimeSetupError
from studio.audio.sfx_library import ensure_builtin_library, register_authorized_asset

MANIFEST = "studio-media.json"
MAX_ASSETS = 100

def find_media(dataset, input_root=Path("/kaggle/input")):
    if not DATASET.fullmatch(dataset):
        raise RuntimeSetupError("Invalid KAGGLE_MEDIA_DATASET; expected owner/dataset-slug.")
    owner, slug = dataset.split("/")
    for folder in (Path(input_root)/slug, Path(input_root)/"datasets"/owner/slug):
        if (folder/MANIFEST).is_file():
            return folder
    raise RuntimeSetupError("Optional media dataset lacks studio-media.json at its root.")

def assets(folder):
    folder = Path(folder)
    manifest = folder/MANIFEST
    if not manifest.is_file() or manifest.stat().st_size > 80_000:
        raise ValueError("Invalid private media manifest")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    entries = data.get("assets", [])
    if data.get("version") != 1 or not isinstance(entries, list) or len(entries)>MAX_ASSETS:
        raise ValueError("Invalid private media manifest")
    seen = set()
    for item in entries:
        if not isinstance(item, dict) or item.get("approved") is not True:
            continue
        aid, kind, name = item.get("id"), item.get("kind"), item.get("file")
        if not isinstance(aid,str) or not re.fullmatch(r"[a-z0-9_]{1,40}", aid) or aid in seen:
            raise ValueError("Invalid private media ID")
        seen.add(aid)
        extensions = {"sfx": {".mp3",".wav",".ogg"}, "reaction": {".mp4",".webm"}}
        if kind not in extensions or not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_. -]{1,100}",name):
            raise ValueError("Invalid private media filename")
        path = (folder/name).resolve()
        if path.parent != folder.resolve() or path.suffix.lower() not in extensions[kind] or not path.is_file():
            raise ValueError("Private media file missing or unsafe")
        if path.stat().st_size > (3_000_000 if kind=="sfx" else 15_000_000):
            raise ValueError("Private media file exceeds size limit")
        if hashlib.sha256(path.read_bytes()).hexdigest() != item.get("sha256"):
            raise ValueError("Private media checksum mismatch")
        tags = item.get("tags", [])
        if not isinstance(tags,list) or not 1 <= len(tags) <= 20 or not all(isinstance(t,str) and re.fullmatch(r"[a-z0-9 -]{2,32}",t) for t in tags):
            raise ValueError("Invalid private media tags")
        if not all(isinstance(item.get(k),str) and 0 < len(item[k]) <= 350 for k in ("license","source")):
            raise ValueError("Private media needs source and rights notes")
        yield {**item, "path":path}

def matches(asset, text):
    return any(re.search(r"(?<!\w)"+re.escape(tag)+r"(?!\w)",text.lower()) for tag in asset["tags"])

def prepare_sfx(plan, folder, sfx_dir):
    """Only match literal context, max one imported cue per shot and six per video.
    Preserve action-specific built-ins if no suitable supplied sound is found.
    """
    choices = [a for a in assets(folder) if a["kind"]=="sfx"]
    ensure_builtin_library(sfx_dir)
    used = set()
    for shot in plan["shots"]:
        if shot.get("is_silent_beat") or len(used)>=6:
            continue
        text = shot.get("narration","")
        candidates = [a for a in choices if a["id"] not in used and matches(a,text)]
        if not candidates:
            continue
        candidate = candidates[0]
        # Replace only semantically compatible existing cues, otherwise avoid stacking.
        existing = shot.get("sfx", [])
        equivalent = candidate.get("replaces", [])
        replace_index = next((i for i,c in enumerate(existing) if c["asset"] in equivalent),None)
        if existing and replace_index is None:
            continue
        category = candidate.get("category","objects")
        register_authorized_asset(candidate["id"],candidate["path"], category,
                                  candidate["id"],candidate["license"],candidate["source"],sfx_dir)
        at = min(max(0,shot["duration"]-.18), shot["duration"]*.35)
        if replace_index is not None:
            at = min(max(0,shot["duration"]-.18),existing[replace_index]["at"])
        cue = {"asset":candidate["id"],"category":category,"at":round(at,3),
               "duration":min(1.1, max(.1,shot["duration"]-at)), "gain_db":-16,
               "reason":"Context matched owner-provided effect", "duck_under_speech":True}
        if replace_index is None:
            # Keep total meaningful cues bounded; room tone doesn't count as an accent.
            if sum(c.get("category") not in {"silence","ambience"} for s in plan["shots"] for c in s.get("sfx",[])) >= 6:
                continue
            shot["sfx"] = [cue]
        else:
            existing[replace_index] = cue
        used.add(candidate["id"])

def overlay_reactions(video, plan, folder, work, width, height, fps):
    """Insert <=2 author-approved muted cards, safe top-right placement, no cropping watermarks."""
    choices = [a for a in assets(folder) if a["kind"]=="reaction"]
    selected, used, cursor = [], set(), 0.
    for shot in plan["shots"]:
        shot_start = cursor
        cursor += shot["duration"]
        if not shot.get("is_silent_beat") and shot["duration"]>=1.0 and len(selected)<2:
            match = next((a for a in choices if a["id"] not in used and matches(a,shot.get("narration",""))),None)
            if match:
                info = json.loads(subprocess.check_output(
                    ["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(match["path"])], timeout=15))
                video_stream = next((v for v in info.get("streams",[]) if v.get("codec_type")=="video"), None)
                if video_stream is None or int(video_stream["width"]) * int(video_stream["height"]) > 3840*2160:
                    continue
                try:
                    clip_duration = float(info["format"]["duration"])
                except (KeyError, ValueError):
                    continue
                dur = min(1.5, shot["duration"]-.2, clip_duration)
                if dur < .25:
                    continue
                selected.append((match, round(shot_start+.1,3),dur))
                used.add(match["id"])
    if not selected:
        return video, []
    cmd=["ffmpeg","-y","-v","error","-i",str(video)]
    for a,_,dur in selected:
        cmd += ["-t",str(dur),"-i",str(a["path"])]
    filters=[]
    w,h = (int(width*.32)//2*2,int(height*.18)//2*2)
    previous="0:v"
    for i,(a,start,dur) in enumerate(selected,1):
        filters.append(f"[{i}:v]fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,setpts=PTS-STARTPTS+{start}/TB[c{i}]")
        filters.append(f"[{previous}][c{i}]overlay=x=W-w-{int(width*.05)}:y={int(height*.12)}:eof_action=pass:repeatlast=0:enable='between(t,{start},{start+dur})'[v{i}]")
        previous=f"v{i}"
    output=Path(work)/"video-with-reactions.mp4"
    cmd += ["-filter_complex_threads","1","-filter_complex",";".join(filters),"-map",f"[{previous}]","-an",
            "-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-threads","2",str(output)]
    subprocess.run(cmd,check=True,timeout=240)
    return output,[{"id":a["id"],"at":start,"duration":round(dur,3),"source":a["source"],"license":a["license"],"muted":True} for a,start,dur in selected]
