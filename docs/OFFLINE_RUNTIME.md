# Offline Kaggle runtime (when internet downloads fail)

If `kaggle kernels logs owner/cloud-video-JOB_ID` reports PyPI DNS or Playwright download errors, the job fails during browser setup, before the 3D render. Turning on GPU or Gemini does not solve this.

## One-time private dataset setup

1. In this repository's **Actions → Build offline Kaggle runtime**, use a successful run (or run manually from main). Download the `kaggle-studio-runtime-python313-linux` artifact.
2. Extract it. It contains `studio-runtime.tar.gz` and `studio-runtime.tar.gz.sha256`. **Do not extract the tar.gz itself.** These files contain only the open-source runtime dependencies and browser, not scripts, media, credentials, or provider keys.
3. On Kaggle, create a **private dataset** and upload those two files at its root. Name it e.g. `studio-runtime-python313`. The included software retains its own third-party licenses; don't claim ownership of the dependencies or make the dataset public.
4. In this repository's Settings → Secrets and variables → Actions → **Repository variables**, add `KAGGLE_RUNTIME_DATASET` with the dataset reference (e.g. `isaactalb/studio-runtime-python313`). Leave `RENDER_ENGINE=studio` and `RENDER_QUALITY=draft`. The new runtime dataset takes precedence over `KAGGLE_INSTALL_BROWSER`; you can set the latter to `false`. Also attach the separate [KittenTTS voice dataset](KITTEN_TTS.md).
5. Submit and approve a fresh short job. The private Kaggle script mounts the dataset, verifies the archive, extracts to temporary storage, installs wheels with `pip --no-index`, then checks Chromium and WebGL2. Speech is produced locally in the private Kaggle notebook by KittenTTS. No speech key is required. No Cloudflare Worker redeploy or Telegram webhook registration is needed.

The pack targets the Linux x86-64 Python **3.13** Kaggle image, as observed in the reported job logs. Kaggle may update its image. If the runtime reports a Python/platform mismatch, rebuild a compatible pack using the target Python version. The image must already have FFmpeg, ffprobe and Chromium's system libraries. The build workflow checks Linux WebGL2 but does not guarantee Kaggle's system library or GPU compatibility. A failed job is never automatically rerendered.

## Diagnosing without another render

```powershell
kaggle kernels status isaactalb/cloud-video-JOB_ID
kaggle kernels logs isaactalb/cloud-video-JOB_ID
```

Run from an authenticated CLI. Don't copy private scripts or secrets into public Actions logs. If a packed runtime fails, inspect the private error and share only the necessary lines; leave the offline pack enabled unless deliberately switching back to internet installation.
