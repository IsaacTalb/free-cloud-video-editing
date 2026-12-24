"""Kaggle browser prerequisites. Network installs require explicit opt-in."""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

REQUIREMENTS = ("playwright==1.58.0", "Pillow==12.0.0", "numpy==2.2.3", "requests==2.32.5")


def ensure_runtime(allow_install=False, network_voice=False):
    packages = dict(zip(("playwright", "PIL", "numpy", "requests"), REQUIREMENTS))
    if network_voice:
        packages["edge_tts"] = "edge-tts==7.4.2"
    missing = [req for module, req in packages.items() if importlib.util.find_spec(module) is None]
    if missing:
        if not (allow_install or (network_voice and missing == ["edge-tts==7.4.2"])):
            raise RuntimeError("Install studio Python dependencies first")
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *missing], check=True, timeout=600)
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg and ffprobe must be present")
    from playwright.sync_api import sync_playwright
    from studio.capture import find_chromium_executable, launch_args
    with sync_playwright() as p:
        exe = find_chromium_executable()
        def probe(executable):
            opts = {"headless": True, "args": launch_args(False)}
            if executable:
                opts["executable_path"] = executable
            with p.chromium.launch(**opts) as browser:
                page = browser.new_page()
                if not page.evaluate("!!document.createElement('canvas').getContext('webgl2')"):
                    raise RuntimeError("Software WebGL2 unavailable")
        try:
            probe(exe)
        except Exception:
            # An already installed Playwright browser may work even if the OS wrapper is broken.
            try:
                probe(None)
                os.environ["STUDIO_PLAYWRIGHT_BROWSER"] = "true"
                return
            except Exception:
                if not allow_install:
                    raise
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium", "--only-shell"], check=True, timeout=600)
            # Prefer the installed Playwright browser over a broken system wrapper.
            probe(None)
            os.environ["STUDIO_PLAYWRIGHT_BROWSER"] = "true"
