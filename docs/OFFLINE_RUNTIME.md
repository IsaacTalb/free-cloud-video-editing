# Offline Kaggle runtime (when internet downloads fail)

If `kaggle kernels logs owner/cloud-video-JOB_ID` reports PyPI DNS or Playwright download errors, the job fails during browser setup, before the 3D render. Turning on GPU or Gemini does not solve this.

## One-time private dataset setup

1. In this repository's **Actions → Build offline Kaggle runtime**, use a successful run (or run manually from main). Download the `kaggle-studio-runtime-python313-linux` artifact.
2. Extract it. It contains `studio-runtime.tar.gz.pack` and `studio-runtime.tar.gz.sha256`. Do not rename or extract the `.pack`. Kaggle automatically expands ordinary archives, so the data container preserves the original checksum. These files contain only the open-source runtime dependencies and browser, not scripts, media, credentials, or provider keys.
3. On Kaggle, create a **private dataset** and upload those two files at its root (create a new version if the dataset already exists). Name it e.g. `studio-runtime-python313`. The included software retains its own third-party licenses; don't claim ownership of the dependencies or make the dataset public.
4. In this repository's Settings → Secrets and variables → Actions → **Repository variables**, add `KAGGLE_RUNTIME_DATASET` with the dataset reference (e.g. `isaactalb/studio-runtime-python313`). Leave `RENDER_ENGINE=studio` and `RENDER_QUALITY=draft`. The new runtime dataset takes precedence over `KAGGLE_INSTALL_BROWSER`; you can set the latter to `false`. Also attach the separate [KittenTTS voice dataset](KITTEN_TTS.md).
5. Submit and approve a fresh short job. The private Kaggle script mounts the dataset, verifies the archive, extracts to temporary storage, installs wheels with `pip --no-index`, then checks Chromium and WebGL2. Speech is produced locally in the private Kaggle notebook by KittenTTS. No speech key is required. No Cloudflare Worker redeploy or Telegram webhook registration is needed.

The pack targets the Linux x86-64 Python **3.13** Kaggle image, as observed in the reported job logs. Kaggle may update its image. If the runtime reports a Python/platform mismatch, rebuild a compatible pack using the target Python version. The image must already have FFmpeg, ffprobe and Chromium's system libraries. The build workflow checks Linux WebGL2 but does not guarantee Kaggle's system library or GPU compatibility. A failed job is never automatically rerendered.

## Diagnosing without another render

```powershell
kaggle kernels status isaactalb/cloud-video-JOB_ID
kaggle kernels logs isaactalb/cloud-video-JOB_ID
```

Run from an authenticated CLI. Don't copy private scripts or secrets into public Actions logs. If a packed runtime fails, inspect the private error and share only the necessary lines; leave the offline pack enabled unless deliberately switching back to internet installation.

If you downloaded the earlier tar.gz release, convert it locally (no redownload required): `python -m runner.prepare_kaggle_pack path/to/studio-runtime.tar.gz --output browser-upload`. Upload only the `.pack` and `.sha256` files.

## Ubuntu 24.04 browser dependency add-on

The live Kaggle diagnostic found `libXcomposite.so.1`, `libatk-1.0.so.0`, `libatk-bridge-2.0.so.0`, and `libatspi.so.0` absent, while the browser archive and Kitten narration both passed. Download the successful **Build Kaggle browser libraries** artifact, extract its ZIP, and add `studio-browser-libs.tar.gz.pack` and `studio-browser-libs.tar.gz.sha256` to a new version of the existing **browser** dataset, keeping its two existing `.pack` and `.sha256` files. No other dataset or variable change. Only Chromium receives the supplemental library path; no internet or root install occurs in Kaggle. This pack is specific to Ubuntu 24.04 x86-64.
