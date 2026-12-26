# Free cloud video editing · Three.js 3D & procedural Short studio

A private, single-creator Telegram → Cloudflare Worker → GitHub Actions → **private Kaggle** video studio. Send a story or scene list in Telegram, review the draft, and explicitly approve it by tapping **Render this draft** or selecting it from **Render list**. Create a draft with `/new blocky [voice:male] Your story` (the `script` keyword is optional), or use explicit `script`, `scenes`, or `idea` mode. Manual `/render <id>` remains supported. The relay packages the offline Three.js studio bundle, runs a private Kaggle kernel, validates the MP4 and retrieves review artifacts, then sends the result privately to the owner chat.

```
Telegram -> Cloudflare Worker (D1 draft/approved job)
                    |
           GitHub Actions dispatch (job ID only)
                    |
        private Kaggle kernel (KittenTTS 2 Nano + Three.js offline)
                    |
   video.mp4 + contact_sheet.jpg + qa.json + audio_cue_sheet.json
                    |
              Telegram owner
```

## Production architecture (v2)

- **Scene director & validated schema** (`studio/director.py`, `studio/schema.py`): converts untrusted narration/scenes into validated JSON shot plans (characters, locations, grounded props, poses, expressions, fatigue progression, camera moves, transitions, and purposeful SFX cues). Strict allowlists and bounds; zero executable code.
- **Offline Three.js WebGL2 engine** (`studio/web/`): single-file vendored `three.module.min.js` (MIT, 0 external CDN calls) driven deterministically by Playwright headless Chromium (`studio/capture.py`) into FFmpeg H.264/AAC (`yuv420p`, `-movflags +faststart`). Supports both CPU SwiftShader (no GPU required) and optional GPU EGL (`KAGGLE_GPU=true`).
- **Articulated 3D character rigs** (`studio/web/engine/characters.js`): full joint hierarchy (pelvis, torso, neck, head, shoulders, elbows, hand prop sockets, hips, knees, shoes), outfits (hoodie, suit, pajamas), hair silhouettes, expressive dynamic faces (blinking, approximate speaking mouth animation, progressive purple fatigue eye bags & reddened sclera), and pose cycles (`walk`, `run`, `sit_type`, `slump`, `sleep`, `open_door`, `shock`, `point`, `hand_over`, `celebrate`, `facepalm`, `shrug`, `think`, `look_around`, `talk`).
- **Reusable 3D environments & props** (`studio/web/engine/environments.js`, `studio/web/engine/props.js`): `town_plaza`, `shop`, `bedroom`, `dorm`, `school`, `street`, `noir_office`, `blueprint_lab`, `map_table`, and `studio` — with procedural PBR textures, shadows, RGB gaming PC with centered spinning fans, animated monitor screen, keyboard, alarm clock, energy cans, bed/duvet, hinged door, cash counter, glowing sleep vials, and streetlamps.
- **12 procedural style engines (prototype, not general cinematic AI generation)**:
  - **7 Three.js 3D WebGL styles**: `blocky` (flagship Roblox-inspired storytime), `mechanical` (exploded cutaway gears/piston), `physics` (macro orbital rings & pendulum), `noir` (chiaroscuro office + rain), `hybrid` (cinematic warm/cool world), `map` (3D relief elevation terrain + beacons), `parallax` (Z-depth ink-wash layers).
  - **8 distinct procedural 2D Canvas styles**: `whiteboard` (progressive ink strokes), `paint` (hand-drawn wobble comedy), `deadpan` (classroom A/B comparison board), `puzzle` (navy blueprint trap vs proof), `editorial` (paper collage + yellow highlighter + data bars), plus three dedicated stickman treatments.
- **Voice-first audio & SFX library** (`studio/kitten_voice.py`, `studio/audio/sfx_library.py`, `studio/audio/mixer.py`):
  - **KittenTTS 2 Nano INT8**, English, runs offline on Kaggle CPU using the separately attached private voice pack. Choose male (Danny), female (Grace), or another named English voice per job. Actual voice/model are validated in QA. No remote speech service or silent fallback.
  - Indexed creator-owned procedural SFX library across all 9 categories (`footsteps`, `doors`, `objects`, `cloth`, `impacts`, `ambience`, `ui`, `reveals`, `comedy`) with provenance in `assets/sfx/manifest.json` — zero copyrighted samples or paid API fetches. Supports importing authorized external audio files via `register_authorized_asset()`.
  - Multitrack mixer outputs **separate editable `narration.wav` and `sfx.wav` tracks**, ducks ambience/SFX beneath speech (`-10.5 dB`), enforces explicit silence beats for punchlines, normalizes via two-pass FFmpeg `loudnorm` (`-14 LUFS`, `-1.5 dBTP`), verifies zero clipping and A/V sync, and emits `audio_cue_sheet.json`.
- **Speech-timed mobile captions** (`studio/web/engine/captions.js`): estimated phrase and word highlighting based on speech waveform energy bounds (not forced alignment) and vertical 9:16 safe zones (no ugly progress bars on cinematic styles).

## Kaggle execution & optional variables

For full first-time Telegram, GitHub, Cloudflare and Kaggle setup see [setup instructions](docs/SETUP.md).

- **Secrets (GitHub Actions only; never embedded in Kaggle kernels)**: `RUNNER_SECRET`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_OWNER_ID`, `KAGGLE_API_TOKEN`.
- **Variables**:
  - `WORKER_URL`, `KAGGLE_OWNER`
  - `RENDER_QUALITY`: `draft` (`720×1280 @ 24fps`, default) or `final` (`1080×1920 @ 30fps`)
  - `RENDER_ENGINE`: `studio` (required for the production Kitten voice pipeline).
  - `KAGGLE_GPU`: `false` (default CPU SwiftShader) or `true` (requests GPU EGL when quota permits; actual browser acceleration must be verified).
  - `KAGGLE_KITTEN_DATASET`: required private English [KittenTTS voice dataset](docs/KITTEN_TTS.md).
  - `KITTEN_TTS_VOICE`: optional default name (Danny) or male/female. Override per job using `[voice:female]` or `[voice:Max]` before narration.
  - `KAGGLE_RUNTIME_DATASET`: optional private runtime dataset (`owner/dataset-slug`). Recommended if PyPI or Chromium downloads fail. See [offline runtime setup](docs/OFFLINE_RUNTIME.md); when configured, browser/dependency installation uses only this dataset and does not enable Kaggle internet.
  - `KAGGLE_INSTALL_BROWSER=true`: opt in to Kaggle internet for installing missing pinned Python packages and Chromium. If unset, the studio requires a preinstalled usable Chromium/Playwright stack and fails clearly if unavailable. Browser page requests remain local-only; no provider keys are embedded. Enable this for the first studio run if the Kaggle image lacks its browser runtime.

## Daniel pilot fixture & local rendering

The flagship 10-shot blocky 3D storytime plan lives at [`examples/daniel_sleep_pc.json`](examples/daniel_sleep_pc.json). Local diagnostic draft (uses built-in placeholder offline narration; production uses Kitten):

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

See [BUILD_STATUS.md](BUILD_STATUS.md) for verified features and limitations.

```sh
npm test
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

### Existing bot upgrade

Set `RENDER_ENGINE=studio`, `RENDER_QUALITY=draft`, your existing `KAGGLE_RUNTIME_DATASET`, and the new `KAGGLE_KITTEN_DATASET` (see [Kitten voice setup](docs/KITTEN_TTS.md)). Existing Gemini settings are no longer read by the live relay; no speech API key is needed. No Worker redeployment is required for voice rendering changes. Deploy the Worker when updating Telegram menus/webhook callbacks. Submit a fresh approved job.

This is still a procedural director, not semantic AI character animation: unseen subjects are limited by the reusable original asset library. 3D maps, physics and mechanisms are schematic, not factual geography or validated simulation. Captions are estimated, not verified word-by-word.

Note: `output/`, `*.mp4`, `*.wav`, `*.mp3`, secrets, and private notebooks are gitignored and never committed. No live Telegram message or Kaggle push is claimed until verified with your own credentials.

### Faster narration and optional creator media

The production KittenTTS voice now defaults to **1.3×** pitch-preserving speed.
Sustained near-silence is shortened before tempo adjustment, and scene/caption
timing is recalculated from the actual post-processed WAV. Natural consonants
and tiny breathing pauses are retained; deliberate reaction beats are brief.
No change to either existing runtime dataset or the Worker is required.
Optionally set the GitHub **repository variable** `NARRATION_SPEED` to
`1.2`, `1.4`, `1.5` or any value between 1.0 and 1.9.

For user-owned or otherwise rights-reviewed media, create a separate **private**
Kaggle dataset containing `studio-media.json` and its referenced MP3/WAV/OGG
files (and optional MP4/WebM reaction clips) at the dataset root. Set repository
variable `KAGGLE_MEDIA_DATASET` to `owner/dataset-slug`. Leave both browser and
Kitten datasets unchanged. The variable is optional: without it, original
procedural effects continue working. Imported effects match explicit script
phrases, avoid unrelated/stacked sounds, and are ducked below dialogue.

A manifest is `{"version":1,"assets":[...]}`. Each item needs a unique snake_case
`id`, `kind` ("sfx" or "reaction"), a root-level `file`, SHA-256 `sha256`,
`approved: true`, `source`, `license`/rights note and literal lowercase
`tags` (e.g. ["surprised","shocked"]). SFX also accepts `category` and
`replaces` (built-in asset IDs for equivalent effects). Unapproved items are
ignored. Reaction cards are small, aspect-preserving, muted and limited to two
brief relevant moments, away from lower captions. Original audio, watermark
and rights choices belong to the creator. Vlipsy's public API is not currently
available and its terms restrict scraping; manually import only individually
selected clips you may use, preserving watermarks, rather than downloading its
library. No media or secret is committed or fetched from the internet during
Kaggle rendering. Review the source rights and required credit before publishing.

Keep `RENDER_QUALITY=draft` for fast 720×1280 at 24fps; choose `final` for
1080×1920 at 30fps when happy with the storyboard. Existing full decode, audio
sync, voice identification and file-size checks still apply.

For an individually downloaded, rights-reviewed clip, use the helper to add
its checksum and metadata without hand-editing JSON (no online download):

```powershell
python -m runner.add_reaction "$HOME\Downloads\studio-media" "C:\path\reaction.mp4" --id surprised_card --tag surprised --tag shocked --source "Original clip page URL" --rights "Describe verified rights or permission"
```

Update the separate media dataset with the new MP4 and revised manifest.
The clip's source audio is not included by default, to protect the narration
and avoid accidentally including music from a film or viral clip.

### Dedicated stickman stories

Three additional original offline styles inspired by the MIT
[Stickman Video Director](https://github.com/doorlessai/stickman-video-director)
code engine: `stickman` (minimal ink), `stickman-pop` (colorful comedy),
and `stickman-retro` (dark retro TV). Use for example
`/new stickman [voice:male] Your story`, then tap **Render this draft**.
They use the same KittenTTS pacing, captions, contextual effects and optional
media cards, without additional APIs or datasets. See [scope and credit](docs/STICKMAN.md).
