"""Deterministic headless Chromium (Playwright) WebGL2 frame capture -> FFmpeg.

Serves studio/web/ strictly on 127.0.0.1 using an ephemeral port so ES modules
work 100% offline. Supports both SwiftShader software WebGL2 (CPU-only Kaggle
and cloud VMs) and hardware GPU EGL when explicitly requested.
"""
from __future__ import annotations

import base64
import functools
import http.server
import io
import json
import os
import shutil
import socketserver
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

WEB_DIR = Path(__file__).resolve().parent / "web"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


class _LocalStaticServer:
    def __init__(self, directory: Path) -> None:
        self.directory = str(directory)
        self.httpd: socketserver.TCPServer | None = None
        self.thread: threading.Thread | None = None
        self.port = 0

    def __enter__(self) -> str:
        handler = functools.partial(_QuietHandler, directory=self.directory)
        socketserver.TCPServer.allow_reuse_address = True
        self.httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return f"http://127.0.0.1:{self.port}"

    def __exit__(self, *args: Any) -> None:
        if self.httpd is not None:
            self.httpd.shutdown()
            self.httpd.server_close()


def find_chromium_executable() -> str | None:
    packed = os.environ.get("STUDIO_PACK_BROWSER_PATH")
    if packed and Path(packed).is_file():
        return packed
    if os.environ.get("STUDIO_PLAYWRIGHT_BROWSER") == "true":
        return None
    for candidate in (
        os.environ.get("CHROME_PATH", ""),
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ):
        if candidate and Path(candidate).is_file():
            return candidate
    for name in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def launch_args(use_gpu: bool = False) -> list[str]:
    base = [
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--ignore-gpu-blocklist",
        "--disable-gpu-sandbox",
        "--disable-extensions",
        "--disable-background-networking",
        "--disable-sync",
        "--mute-audio",
    ]
    if use_gpu:
        return base + ["--use-gl=angle", "--use-angle=gl-egl"]
    return base + ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]


def _decode_data_url(data_url: str) -> bytes:
    idx = data_url.find(",")
    if idx == -1:
        raise RuntimeError("Invalid canvas data URL")
    return base64.b64decode(data_url[idx + 1:])


def build_contact_sheet(frames: list[tuple[str, bytes]], out_path: Path, cols: int = 5) -> Path:
    """Create a labeled contact sheet from representative rendered shots."""
    if not frames:
        raise ValueError("No keyframes provided for contact sheet")
    thumb_w, thumb_h = 270, 480
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb_w + (cols + 1) * 12, rows * (thumb_h + 34) + 12), "#11161f")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    for i, (label, img_bytes) in enumerate(frames):
        r, c = divmod(i, cols)
        x = 12 + c * (thumb_w + 12)
        y = 12 + r * (thumb_h + 34)
        im = Image.open(io.BytesIO(img_bytes)).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y))
        draw.text((x + 4, y + thumb_h + 7), label[:28], fill="#e8eef6", font=font)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="JPEG", quality=90)
    return out_path


def capture_plan_to_video(
    plan: dict[str, Any],
    video_only_path: Path,
    contact_sheet_path: Path | None = None,
    keyframes_dir: Path | None = None,
    width: int = 720,
    height: int = 1280,
    fps: int = 30,
    use_gpu: bool = False,
    crf: int = 20,
    jpeg_quality: float = 0.93,
) -> dict[str, Any]:
    """Deterministically capture every frame of a shot plan into an H.264 MP4."""
    from playwright.sync_api import sync_playwright
    from studio.browser_libs import browser_env

    total_duration = float(plan.get("total_duration") or sum(s["duration"] for s in plan["shots"]))
    total_frames = max(1, int(round(total_duration * fps)))
    exe = find_chromium_executable()

    # Precompute midpoint capture time for each shot for contact sheet / review
    shot_midpoints: list[tuple[int, int, str]] = []
    cursor = 0.0
    for i, s in enumerate(plan["shots"]):
        mid_t = cursor + s["duration"] * 0.58
        mid_f = min(total_frames - 1, max(0, int(round(mid_t * fps))))
        label = f"{i+1:02d} {s['beat']} ({s['shot_type']})"
        shot_midpoints.append((mid_f, i, label))
        cursor += s["duration"]
    midpoint_map = {f: (i, lbl) for f, i, lbl in shot_midpoints}

    video_only_path.parent.mkdir(parents=True, exist_ok=True)
    if keyframes_dir is not None:
        keyframes_dir.mkdir(parents=True, exist_ok=True)

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "medium" if width >= 1080 else "fast",
        "-crf", str(crf), "-pix_fmt", "yuv420p", "-r", str(fps),
        "-movflags", "+faststart", str(video_only_path),
    ]

    keyframe_records: list[tuple[str, bytes]] = []
    t_start = time.monotonic()
    console_errors: list[str] = []

    with _LocalStaticServer(WEB_DIR) as base_url, sync_playwright() as p:
        launch_kw: dict[str, Any] = {"headless": True, "args": launch_args(use_gpu=use_gpu), "env": browser_env()}
        if exe:
            launch_kw["executable_path"] = exe
        browser = p.chromium.launch(**launch_kw)
        try:
            context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
            page = context.new_page()
            # Block any accidental external HTTP requests; everything must be 100% local/offline.
            page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base_url) or route.request.url.startswith("data:") else route.abort())
            page.on("pageerror", lambda err: console_errors.append(str(err)))
            page.goto(f"{base_url}/index.html", wait_until="load", timeout=30000)

            init_info = page.evaluate("([plan, w, h]) => window.STUDIO.load(plan, w, h)", [plan, width, height])
            if not init_info or not init_info.get("ok"):
                raise RuntimeError("Studio WebGL renderer failed to initialize")

            proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            try:
                assert proc.stdin is not None
                for f_idx in range(total_frames):
                    t_sec = f_idx / fps
                    data_url = page.evaluate(
                        "([t, q]) => { window.STUDIO.renderFrame(t); return window.STUDIO.getDataURL('image/jpeg', q); }",
                        [t_sec, jpeg_quality],
                    )
                    jpg = _decode_data_url(data_url)
                    proc.stdin.write(jpg)
                    if f_idx in midpoint_map:
                        si, lbl = midpoint_map[f_idx]
                        keyframe_records.append((lbl, jpg))
                        if keyframes_dir is not None:
                            (keyframes_dir / f"shot_{si+1:02d}.jpg").write_bytes(jpg)
                proc.stdin.close()
                rc = proc.wait(timeout=300)
                if rc != 0:
                    err = (proc.stderr.read() if proc.stderr else b"").decode("utf-8", errors="ignore")
                    raise RuntimeError(f"FFmpeg encode failed ({rc}): {err[:240]}")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        finally:
            browser.close()

    if console_errors:
        raise RuntimeError("Browser reported a page error; output rejected")
    elapsed = time.monotonic() - t_start
    if contact_sheet_path is not None and keyframe_records:
        build_contact_sheet(keyframe_records, contact_sheet_path)

    return {
        "mode": init_info.get("mode", "webgl2"),
        "webgl_renderer": init_info.get("renderer", "unknown"),
        "use_gpu": use_gpu,
        "width": width,
        "height": height,
        "fps": fps,
        "frames": total_frames,
        "duration": round(total_duration, 3),
        "render_seconds": round(elapsed, 2),
        "frames_per_second": round(total_frames / max(0.01, elapsed), 2),
        "ms_per_frame": round((elapsed / max(1, total_frames)) * 1000.0, 1),
        "console_errors": console_errors[:5],
    }


def capture_single_frame(plan: dict[str, Any], time_sec: float = 1.0, width: int = 360, height: int = 640, use_gpu: bool = False) -> bytes:
    """Capture a single deterministic JPEG frame (fast verification helper)."""
    from playwright.sync_api import sync_playwright
    from studio.browser_libs import browser_env

    exe = find_chromium_executable()
    with _LocalStaticServer(WEB_DIR) as base_url, sync_playwright() as p:
        launch_kw: dict[str, Any] = {"headless": True, "args": launch_args(use_gpu=use_gpu), "env": browser_env()}
        if exe:
            launch_kw["executable_path"] = exe
        browser = p.chromium.launch(**launch_kw)
        try:
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base_url) or route.request.url.startswith("data:") else route.abort())
            page.goto(f"{base_url}/index.html", wait_until="load", timeout=30000)
            page.evaluate("([plan, w, h]) => window.STUDIO.load(plan, w, h)", [plan, width, height])
            data_url = page.evaluate("([t]) => { window.STUDIO.renderFrame(t); return window.STUDIO.getDataURL('image/jpeg', 0.9); }", [time_sec])
            return _decode_data_url(data_url)
        finally:
            browser.close()
