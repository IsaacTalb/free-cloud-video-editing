"""Real WebGL/Canvas visual smoke + optional full silent pilot, without provider APIs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageStat
from playwright.sync_api import sync_playwright
from studio.capture import (_LocalStaticServer, WEB_DIR, launch_args, find_chromium_executable,
                            _decode_data_url, build_contact_sheet, capture_plan_to_video)
from studio.director import build_daniel_sleep_pc_plan, direct_job

FIXTURES = {
    "blocky": "A student buys a computer. He types on the keyboard.",
    "mechanical": "A gear transfers motion to another gear. A piston moves up and down.",
    "physics": "A pendulum swings. A spinning top rotates on its tip.",
    "noir": "The detective finds a book. A door opens.",
    "hybrid": "A robot buys a hat. A fish swims in a bowl.",
    "map": "A river crosses a mountain range. The city sits by the coast.",
    "parallax": "A car travels through a forest. A moon rises above the valley.",
    "whiteboard": "A magnet attracts iron. A spinning top rotates.",
    "paint": "A chicken wears a hat. A fish buys a car.",
    "deadpan": "A student reads a book. A robot holds a phone.",
    "puzzle": "A gear turns. A magnet moves toward iron.",
    "stickman": "A boy walks into a shop. He holds a book and smiles.",
    "stickman-pop": "A student types on a keyboard. His friend is shocked.",
    "stickman-retro": "A man runs down the street. He opens a door.",
    "editorial": "A school buys 20 computers. The students use 12 laptops.",
}


def smoke(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    results, frames = [], []
    with _LocalStaticServer(WEB_DIR) as url, sync_playwright() as p:
        kwargs = {"headless": True, "args": launch_args()}
        exe = find_chromium_executable()
        if exe:
            kwargs["executable_path"] = exe
        with p.chromium.launch(**kwargs) as browser:
            page = browser.new_page(viewport={"width": 270, "height": 480})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url) or r.request.url.startswith("data:") else r.abort())
            for style, prompt in FIXTURES.items():
                page.goto(url + "/index.html", wait_until="load")
                plan = direct_job({"style": style, "kind": "script", "prompt": prompt}, target_fps=12)
                info = page.evaluate("p=>STUDIO.load(p,270,480)", plan)
                t = 0.0
                for i, shot in enumerate(plan["shots"]):
                    img = _decode_data_url(page.evaluate('t=>{STUDIO.renderFrame(t);return STUDIO.getDataURL("image/jpeg",0.9)}', t+shot["duration"]*.55))
                    name = f"{style}-{i+1}"
                    path = out / f"{name}.jpg"
                    path.write_bytes(img)
                    with Image.open(path) as im:
                        assert im.size == (270,480)
                        assert max(ImageStat.Stat(im.convert("RGB")).stddev) > 8, name
                    frames.append((name,img))
                    if style.startswith("stickman"):
                        from io import BytesIO
                        from PIL import ImageChops
                        early = _decode_data_url(page.evaluate('t=>{STUDIO.renderFrame(t);return STUDIO.getDataURL("image/png")}', t+shot["duration"]*.12))
                        late = _decode_data_url(page.evaluate('t=>{STUDIO.renderFrame(t);return STUDIO.getDataURL("image/png")}', t+shot["duration"]*.83))
                        a=Image.open(BytesIO(early)).convert("RGB").crop((0,72,270,326))
                        b=Image.open(BytesIO(late)).convert("RGB").crop((0,72,270,326))
                        assert ImageChops.difference(a,b).getbbox(), name+" has no visual action"
                        assert info["mode"]=="2d-canvas", name
                    t += shot["duration"]
                assert not errors, errors
                results.append({"style": style,"mode": info["mode"],"renderer":info["renderer"],"shots":len(plan["shots"])})
                print(style, info["mode"], flush=True)
    build_contact_sheet(frames,out/"style-contact-sheet.jpg",cols=4)
    (out/"style-qa.json").write_text(json.dumps(results,indent=2)+"\n")


def staged_story_smoke(out: Path):
    # Synthetic test only: no private Telegram script or provider requests.
    prompt = ("Maya tried to sleep. She had a test in five hours. Her brain called a meeting. "
              "They remembered an embarrassing memory. She imagined an argument. "
              "They calculated how rich she would be if she invested. A brain cell raised its hand. "
              "Did we submit the assignment? She sat up. It was overdue.\nSFX: bell, typing, whoosh, alarm, impact.")
    plan=direct_job({"style":"stickman-pop","kind":"script","prompt":prompt},target_fps=12)
    # Exercise full portrait frame path and all distinct compositions at a bounded resolution.
    for shot in plan["shots"]:
        shot["duration"]=1.0
    plan["total_duration"]=float(len(plan["shots"]))
    result=capture_plan_to_video(plan,out/"staged-story.mp4",out/"staged-story-contact.jpg",width=360,height=640,fps=12)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out/"staged-story.mp4"),"-f","null","-"],check=True,timeout=60)
    assert result["mode"]=="2d-canvas" and result["frames"]==12*len(plan["shots"]) and not result["console_errors"],result
    assert all("SFX:" not in shot["narration"] for shot in plan["shots"])
    (out/"staged-story-qa.json").write_text(json.dumps({**result,"stages":[s["scene_variant"] for s in plan["shots"]]},indent=2)+"\n")
    print("staged-story",result,flush=True)


def pilot(out: Path):
    out.mkdir(parents=True,exist_ok=True)
    plan = build_daniel_sleep_pc_plan(fps=12)
    result = capture_plan_to_video(plan, out/"daniel-visual-pilot.mp4",out/"daniel-contact-sheet.jpg",
                                   width=360,height=640,fps=12)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out/"daniel-visual-pilot.mp4"),"-f","null","-"],check=True,timeout=180)
    (out/"daniel-qa.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result, flush=True)
    # A short full portrait encode through the actual new renderer, without voice/provider calls.
    stickman = direct_job({"style":"stickman-pop","kind":"script","prompt":"A boy walks into a shop. His friend is shocked."},target_fps=12)
    for shot in stickman["shots"]:
        shot["duration"] = 2.0
    stickman["total_duration"] = 4.0
    result = capture_plan_to_video(stickman,out/"stickman-visual-pilot.mp4",out/"stickman-contact-sheet.jpg",width=360,height=640,fps=12)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out/"stickman-visual-pilot.mp4"),"-f","null","-"],check=True,timeout=60)
    assert result["mode"]=="2d-canvas" and result["frames"]==48 and not result["console_errors"],result
    (out/"stickman-qa.json").write_text(json.dumps(result,indent=2)+"\n")
    print("stickman-pilot",result,flush=True)

if __name__ == "__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--out",type=Path,required=True)
    cli.add_argument("--pilot",action="store_true")
    args=cli.parse_args()
    smoke(args.out)
    if args.pilot:
        pilot(args.out)
        staged_story_smoke(args.out)
