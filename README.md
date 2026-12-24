# Free cloud video editing · Three.js 3D & procedural Short studio

A private, single-creator Telegram → Cloudflare Worker → GitHub Actions → **private Kaggle** video studio. Send a story or scene list in Telegram, review the draft, and explicitly approve it with `/render <id>`. The relay packages the offline Three.js studio bundle, runs a private Kaggle kernel, validates the MP4, contact sheet, and audio cue sheet, and sends the result privately to the owner chat.

```
Telegram -> Cloudflare Worker (D1 draft/approved job)
                    |
           GitHub Actions dispatch (job ID only)
                    |
     Gemini 3.8 Flash TTS (optional, strict no-fallback)
                    |
        private Kaggle kernel (226 KB offline Three.js bundle)
                    |
   video.mp4 + contact_sheet.jpg + qa.json + audio_cue_sheet.json
                    |
              Telegram owner
```

## Production architecture (v2)

- **Scene director & validated schema** (`studio/director.py`, `studio/schema.py`): converts untrusted narration/scenes into validated JSON shot plans (characters, locations, grounded props, poses, expressions, fatigue progression, camera moves, transitions, and purposeful SFX cues). Strict allowlists and bounds; zero executable code.
- **Offline Three.js WebGL2 engine** (`studio/web/`): single-file vendored `three.module.min.js` (MIT, 0 external CDN calls) driven deterministically by Playwright headless Chromium (`studio/capture.py`) into FFmpeg H.264/AAC (`yuv420p`, `-movflags +faststart`). Supports both CPU SwiftShader (no GPU required) and optional GPU EGL (`KAGGLE_GPU=true`).
- **Articulated 3D character rigs** (`studio/web/engine/characters.js`): full joint hierarchy (pelvis, torso, neck, head, shoulders, elbows, hand prop sockets, hips, knees, shoes), outfits (hoodie, suit, pajamas), hair silhouettes, expressive dynamic faces (blinking, lip-sync mouth, progressive purple fatigue eye bags & reddened sclera), and pose cycles (`walk`, `run`, `sit_type`, `slump`, `sleep`, `open_door`, `shock`, `point`, `hand_over`, `celebrate`, `facepalm`, `shrug`, `think`, `look_around`, `talk`).
- **Reusable 3D environments & props** (`studio/web/engine/environments.js`, `studio/web/engine/props.js`): `town_plaza`, `shop`, `bedroom`, `dorm`, `school`, `street`, `noir_office`, `blueprint_lab`, `map_table`, and `studio` — with procedural PBR textures, shadows, RGB gaming PC with centered spinning fans, animated monitor screen, keyboard, alarm clock, energy cans, bed/duvet, hinged door, cash counter, glowing sleep vials, and streetlamps.
- **All 12 styles genuinely differentiated**:
  - **7 Three.js 3D WebGL styles**: `blocky` (flagship Roblox-inspired storytime), `mechanical` (exploded cutaway gears/piston), `physics` (macro orbital rings & pendulum), `noir` (chiaroscuro office + rain), `hybrid` (cinematic warm/cool world), `map` (3D relief elevation terrain + beacons), `parallax` (true Z-depth ink-wash layers).
  - **5 distinct procedural 2D Canvas styles**: `whiteboard` (progressive ink strokes), `paint` (hand-drawn wobble comedy), `deadpan` (classroom A/B comparison board), `puzzle` (navy blueprint trap vs proof), `editorial` (paper collage + yellow highlighter + data bars).
- **Voice-first audio & SFX library** (`runner/gemini_voice.py`, `studio/audio/sfx_library.py`, `studio/audio/mixer.py`):
  - **Gemini 3.8 Flash TTS** (`ENABLE_GEMINI_TTS=true`) uses per-shot emotional direction metadata and consistent character voices. Exposes exact model and voice in `qa.json` and Telegram captions. **Never silently falls back** to robotic TTS if Gemini fails; never retries ambiguous external calls.
  - Indexed creator-owned procedural SFX library across all 9 categories (`footsteps`, `doors`, `objects`, `cloth`, `impacts`, `ambience`, `ui`, `reveals`, `comedy`) with provenance in `assets/sfx/manifest.json` — zero copyrighted samples or paid API fetches. Supports importing authorized external audio files via `register_authorized_asset()`.
  - Multitrack mixer outputs **separate editable `narration.wav` and `sfx.wav` tracks**, ducks ambience/SFX beneath speech (`-10.5 dB`), enforces explicit silence beats for punchlines, normalizes via two-pass FFmpeg `loudnorm` (`-14 LUFS`, `-1.5 dBTP`), verifies zero clipping and A/V sync, and emits `audio_cue_sheet.json`.
- **Speech-timed mobile captions** (`studio/web/engine/captions.js`): aligned to actual speech waveform energy bounds with active word highlighting and vertical 9:16 safe zones (no ugly progress bars on cinematic styles).

## Kaggle execution & optional variables

- **Secrets (GitHub Actions only; never embedded in Kaggle kernels)**: `RUNNER_SECRET`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_OWNER_ID`, `KAGGLE_API_TOKEN`, optional `GEMINI_API_KEY`.
- **Variables**:
  - `WORKER_URL`, `KAGGLE_OWNER`
  - `RENDER_QUALITY`: `draft` (`720×1280 @ 24fps`, default) or `final` (`1080×1920 @ 30fps`)
  - `RENDER_ENGINE`: `studio` (default, packages the offline 226 KB Three.js bundle into a single private Kaggle script) or `legacy` (older Pillow storyboard)
  - `KAGGLE_GPU`: `false` (default CPU SwiftShader) or `true` (enables GPU EGL when quota permits)
  - `ENABLE_GEMINI_TTS`: `true` to enable verified `gemini-3.8-flash-tts` narration
  - `GEMINI_TTS_MODEL`: `gemini-3.8-flash-tts` (default) or `gemini-3.8-flash-lite-tts`
  - `GEMINI_TTS_VOICE`: `Charon` (default), `Kore`, `Puck`, `Aoede`, `Fenrir`, `Zephyr`, `Achernar`, `Orus`, `Leda`
  - `GEMINI_TTS_MAX_REQUESTS`: default `12` (range `1–16`)

## Daniel pilot fixture & local rendering

The flagship 10-shot blocky 3D storytime plan lives at [`examples/daniel_sleep_pc.json`](examples/daniel_sleep_pc.json). Local draft render (uses explicit offline draft TTS when Gemini is unset):

```sh
python3 -m studio.audio.sfx_library
python3 -c "
import json
from pathlib import Path
from studio.pipeline import render_studio_job
plan = json.loads(Path('examples/daniel_sleep_pc.json').read_text())
job = {'id': 'danielpilot01', 'style': 'blocky', 'kind': 'script', 'prompt': 'Daniel sold his sleep to buy a gaming computer.'}
print(json.dumps(render_studio_job(job, Path('output/daniel_draft'), shot_plan=plan, width=720, height=1280, fps=24), indent=2))
"
```

## Verification & tests

```sh
npm test
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Note: `output/`, `*.mp4`, `*.wav`, `*.mp3`, secrets, and private notebooks are gitignored and never committed. No live Telegram message or Kaggle push is claimed until verified with your own credentials.
