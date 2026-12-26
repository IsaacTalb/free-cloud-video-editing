"""Kaggle browser prerequisites. Network installs require explicit opt-in."""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

from studio.runtime_pack import RuntimeSetupError, find_pack, install_pack

REQUIREMENTS = ("playwright==1.58.0", "Pillow==12.0.0", "numpy==2.2.3", "requests==2.32.5")


def ensure_runtime(allow_install=False, network_voice=False, runtime_dataset="", runtime_folder=None):
    packages = dict(zip(("playwright", "PIL", "numpy", "requests"), REQUIREMENTS))
    if network_voice:
        packages["edge_tts"] = "edge-tts==7.4.2"
    if runtime_dataset or runtime_folder:
        folder = Path(runtime_folder) if runtime_folder else find_pack(runtime_dataset)
        from studio.browser_libs import install_browser_libs
        dest = install_pack(folder, list(packages.values()))
        install_browser_libs(folder)
        # Use the verified headless shell directly. The explicit executable
        # avoids Playwright probing a different system browser.
        bins = sorted((dest / "browsers").glob("chromium_headless_shell-*/**/chrome-headless-shell"))
        if not bins:
            bins = sorted((dest / "browsers").glob("chromium_headless_shell-*/**/headless_shell"))
        if bins:
            os.environ["STUDIO_PACK_BROWSER_PATH"] = str(bins[0])
        allow_install = False  # never fall back to network installation with a supplied pack
    missing = [req for module, req in packages.items() if importlib.util.find_spec(module) is None]
    if missing:
        if runtime_dataset or runtime_folder:
            raise RuntimeSetupError("Offline pack did not install all required Python dependencies.")
        if not (allow_install or (network_voice and missing == ["edge-tts==7.4.2"])):
            raise RuntimeSetupError("Missing Python dependencies; attach the offline runtime pack or enable internet installation.")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                            "--retries", "0", "--timeout", "20", *missing], check=True, timeout=180)
        except (subprocess.SubprocessError, OSError):
            raise RuntimeSetupError("Python dependency download failed; attach the offline Kaggle runtime pack.") from None
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeSetupError("FFmpeg and ffprobe are missing from the runtime.")
    from playwright.sync_api import sync_playwright
    from studio.capture import find_chromium_executable, launch_args
    from studio.browser_libs import browser_env
    with sync_playwright() as p:
        exe = find_chromium_executable()
        def probe(executable):
            opts = {"headless": True, "args": launch_args(False), "env": browser_env()}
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
                    raise RuntimeSetupError("Chromium/WebGL2 unavailable; check the offline runtime and system libraries.") from None
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium", "--only-shell"], check=True, timeout=600)
            # Prefer the installed Playwright browser over a broken system wrapper.
            probe(None)
            os.environ["STUDIO_PLAYWRIGHT_BROWSER"] = "true"
