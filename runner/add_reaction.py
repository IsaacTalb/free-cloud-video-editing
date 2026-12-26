"""Register one individually selected, owner-reviewed reaction clip for offline cards."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

def register(folder, clip, asset_id, tags, source, rights):
    folder, clip = Path(folder), Path(clip)
    if not re.fullmatch(r"[a-z0-9_]{1,40}", asset_id):
        raise ValueError("Use a lowercase snake_case ID")
    if not clip.is_file() or clip.suffix.lower() not in {".mp4",".webm"} or not 0 < clip.stat().st_size <= 15_000_000:
        raise ValueError("Use a local MP4/WebM up to 15 MB")
    if not 1 <= len(tags) <= 20 or not all(re.fullmatch(r"[a-z0-9 -]{2,32}",t) for t in tags):
        raise ValueError("Use one or more specific lowercase reaction tags")
    if not 0 < len(source.strip()) <= 350 or not 0 < len(rights.strip()) <= 350:
        raise ValueError("Provide original source and reviewed usage rights")
    folder.mkdir(parents=True, exist_ok=True)
    manifest=folder/"studio-media.json"
    data=json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {"version":1,"assets":[]}
    if data.get("version")!=1 or not isinstance(data.get("assets"),list) or len(data["assets"])>=100 or any(a.get("id")==asset_id for a in data["assets"]):
        raise ValueError("Invalid manifest or duplicate asset ID")
    dest=folder/(asset_id+clip.suffix.lower())
    if dest.exists():
        raise FileExistsError(dest)
    shutil.copyfile(clip,dest)
    data["assets"].append({"id":asset_id,"kind":"reaction","file":dest.name,
        "sha256":hashlib.sha256(dest.read_bytes()).hexdigest(),"approved":True,
        "tags":tags,"source":source,"license":rights})
    manifest.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("clip",type=Path)
    parser.add_argument("--id",required=True)
    parser.add_argument("--tag",action="append",required=True)
    parser.add_argument("--source",required=True)
    parser.add_argument("--rights",required=True,help="Creator's verified rights/permission note")
    a=parser.parse_args()
    register(a.folder,a.clip,a.id,a.tag,a.source,a.rights)
    print("Registered muted reaction card. Upload the updated media manifest and clip to your private dataset.")
if __name__=="__main__":main()
