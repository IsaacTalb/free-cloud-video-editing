# Free cloud video editing · Telegram storyboard studio

A private, single-creator bot workflow. Send a script, scene list or idea to Telegram; review the draft and approve it. The Cloudflare Worker stores jobs in D1 and dispatches a GitHub Actions relay. The relay claims the approved job, submits a **private** Kaggle Python kernel, polls its status, validates the returned MP4 and sends the video to your Telegram chat. No local laptop needs to stay online.

```
Telegram -> Worker webhook -> D1 draft/approved job
                                  |
                         GitHub Actions dispatch (ID only)
                                  |
                           private Kaggle kernel
                                  |
                      validated MP4 -> Telegram owner
```

## Current release: useful storyboard preview, not a complete AI film generator

All 12 supplied creative briefs are represented by selectable original style directions in `src/styles.json`. The current renderer makes **720×1280, 24 fps, H.264/AAC** animated 2D previews with 12 distinct visual treatments, topic-aware illustrated props and character motifs, action cues, layered scenes, schematic and editorial compositions, real speech when the selected TTS engine is available, phrase captions, an estimated loudness-normalized mix and decode QA. It does not pretend that symbolic gears/maps are accurate simulations, or that they are 3D. The previews are explicitly labeled. The small original illustration library recognizes common subjects in each narration beat; unfamiliar subjects get an honest text treatment rather than unrelated fake footage. Style names and IDs are unchanged. The runner refreshes the style registry from the current GitHub checkout, so visual upgrades do not require a Worker redeploy. No arbitrary generated code executes. No pretrained video/image generator, real terrain, character rig, reference scraping or cinematic 3D engine is implemented yet.

Text scripts and scene narration do not require an LLM. Idea mode can use a locally attached chat-capable Transformers model on Kaggle (see below). It generates narration, not a scene-specific 3D film. Default offline mode requires no paid API calls; optional Gemini TTS is subject to your account’s pricing. Kaggle, Actions, D1 and Workers are still subject to provider limits, account eligibility, and changes in terms. Do not bypass quotas or competition rules. A real end-to-end run requires your own accounts and credentials and is not yet verified.

## Telegram commands

- Send plain narration directly (defaults to paint comedy).
- `/styles` — list all 12 creative briefs.
- `/new physics script Why a spinning top stays upright...` — exact script.
- `/new paint scenes A chicken enters a courtroom.\nThe judge is a fox.` — put each narrated beat on a new line.
- `/new noir idea A fictional detective discovers a missing painting` — local-model story idea, requires optional model configuration.
- `/render <id>` — approve the draft and start rendering (required for every new job).
- `/status` or `/status <id>` — current state.
- `/cancel <id>` — cancel a draft or queued job; running Kaggle notebooks must be checked in Kaggle.

The job ID is not secret; the script stays in D1 and the private Kaggle notebook, not the public Actions log or dispatch payload. The bot sends only to its configured owner. The cap is 3 active jobs, 6 accepted jobs in a rolling day, 90 seconds per preview, under 49 MB per MP4. GitHub Actions serializes jobs; stale running jobs become needs_review, never auto-render again. A failed or uncertain send is not automatically repeated. Review the private notebook before submitting a replacement job. D1 completed/draft job data expires after 7 days; private Kaggle notebooks and Telegram messages remain until you delete them separately.

## One-time setup (free tiers, no paid services required)

1. In Telegram use a **dedicated video bot** token from BotFather. If the bot you already created is video-only, keep it; otherwise create a separate bot. Do not reuse a token connected to OpenClaw or another polling/webhook application. [Telegram disables polling when a webhook is registered](https://core.telegram.org/bots/api#getupdates), including [OpenClaw's default transport](https://docs.openclaw.ai/channels/telegram/transports). The video workflow runs independently of OpenClaw; it does not keep your local OpenClaw gateway online. Obtain your numeric private Telegram user ID (the `message.from.id` from a private /start update in the Bot API, if no webhook is already configured). Never post the token, access keys or your private prompts in the public repo or chat.
2. In your GitHub account create a fine-grained PAT restricted to **this repository**, with Actions read/write permission for workflow dispatch. Create a random runner secret and a distinct Telegram webhook secret, e.g. with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Treat these as passwords.
3. In a clone of this repo:
   ```sh
   npm ci
   npx wrangler login
   npx wrangler d1 create cloud-video-jobs
   ```
   Replace only the placeholder database ID in `wrangler.jsonc` with the returned D1 ID. Then:
   ```sh
   npx wrangler d1 migrations apply cloud-video-jobs --remote
   npx wrangler secret put TELEGRAM_BOT_TOKEN
   npx wrangler secret put TELEGRAM_WEBHOOK_SECRET
   npx wrangler secret put TELEGRAM_OWNER_ID
   npx wrangler secret put RUNNER_SECRET
   npx wrangler secret put GITHUB_TOKEN
   npx wrangler deploy
   ```
   Enter each value at the hidden prompt. If your account needs initial Worker creation, deploy with the D1 binding first (unconfigured webhook returns 503), then add secrets and redeploy. Keep Worker on your existing Free plan; don't enable paid products just for this demo. Visit `<worker-url>/health` and check `configured:true`.
4. GitHub repository -> Settings -> Secrets and variables -> Actions:
   - **Secrets:** `RUNNER_SECRET` (same as Worker), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_OWNER_ID`, `KAGGLE_API_TOKEN` (create in your own Kaggle settings; use current API token, not another user's token).
   - **Variables:** `WORKER_URL` (deployed HTTPS origin, no path), `KAGGLE_OWNER` (your Kaggle username).
   - Optional Gemini TTS: add secret `GEMINI_API_KEY` from [AI Studio](https://aistudio.google.com/api-keys) and variable `ENABLE_GEMINI_TTS=true`. Set `GEMINI_TTS_VOICE=Charon` (default) or `Puck`, `Kore`, `Aoede`, `Fenrir`, `Zephyr`, `Achernar`, `Orus`, `Leda`. Default model is `gemini-3.8-flash-tts`; optional `GEMINI_TTS_MODEL=gemini-3.8-flash-lite-tts` for lower cost. Optional `GEMINI_TTS_MAX_REQUESTS` defaults to 12, range 1–16. Gemini mode supports script/scenes, not local-model idea jobs yet. Approving a job invokes one request per beat, without retries; over-limit jobs fail before making calls. Uses actual clip durations for caption beats, no fabricated word timings. GitHub calls Gemini; only compressed audio, not the API key, goes to the private Kaggle notebook. No Worker redeployment needed. Both models have free-tier availability subject to limits; paid projects may incur costs and free-tier input may be used to improve products. See [pricing](https://aistudio.google.com/docs/pricing#gemini-3.8-flash-tts) before enabling. Audio output is not automatically verified for spoken-word accuracy; review the result.
   - Optional: `ENABLE_NETWORK_TTS=true`. This enables Kaggle internet and sends narration to the online Edge TTS service, with no guarantee of availability or licensing suitability. Leave both external voice flags unset for no external TTS; uses Flite or eSpeak if installed in Kaggle. If neither is available, the job fails honestly instead of delivering silent audio. Default narration supports English. Adapt voice/Unicode fonts for Burmese before promising that language.
   - Optional idea mode: `KAGGLE_MODEL_DATASET` (owner/dataset-slug of an authorized model snapshot), `KAGGLE_MODEL_PATH` (absolute directory under /kaggle/input with model/tokenizer), `KAGGLE_GPU=true` only if your quota permits. Models load offline with trust_remote_code disabled. No weights or access tokens go into this public repo. The model needs a supported chat template and sufficient Kaggle memory. Review generated narration and factual claims.
5. Register Telegram only after setup. From the repo, install requests into a virtual environment then run `python runner/setup_telegram.py https://YOUR-WORKER.workers.dev`. Enter the same Telegram token and webhook secret at the hidden prompts. The helper refuses to replace a different existing webhook unless explicitly requested, but cannot detect a bot already connected through polling. Confirm this is your dedicated video bot before registering. Check `/start` in your private bot.
6. First acceptance: send `/new paint script A robot buys a hat. It asks for a raise.` -> approve with `/render <id>`. In Actions, inspect **Kaggle video relay**. In Kaggle verify the new notebook is private and completes. Receive the playable MP4 via Telegram, then check the final `/status`. If the Worker is configured but jobs stay queued, check the repository Actions token/workflow permission and cron. Do not retry a running or uncertain job blindly.

### Deploy from GitHub instead of your laptop

Create the dedicated D1 database in Cloudflare first and copy its ID. Add repository Actions variables `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_D1_ID`, and secrets `CLOUDFLARE_API_TOKEN` (scoped to the correct account, Worker scripts and D1 edit), `TELEGRAM_WEBHOOK_SECRET`, `DISPATCH_PAT` (the fine-grained Actions token), plus the secrets in step 4. Run **Deploy Cloudflare Worker** from Actions manually on main. This runs migrations only against the explicitly configured database and does not register the Telegram webhook automatically. Copy the verified Worker URL into `WORKER_URL`, then follow step 5. Never enable a paid plan for this workflow. Do not reuse a GP production D1 binding.

## Skill integration roadmap

The supplied skills share a review gate before render, beat-driven narration, time-synchronized action/captions, original/licensed assets, deterministic timeline, headless frame capture, technical and visual QA. This release implements the approval and delivery spine; the profile registry gives the next scene director the visual direction. Further production stages:

1. Add a constrained JSON scene planner (shot, narrative beat, object IDs, camera, action, caption, foley), and show generated narration/shot list for a second approval for idea jobs.
2. Build true scene-specific renderers: SVG/Canvas whiteboard/cartoon/puzzle/editorial; Three.js mechanical/physics/blocky/hybrid/noir; licensed satellite maps, and illustrated multilayer parallax. Prevent unsupported 3D output from being presented as complete.
3. Word-level TTS timing (not approximated), sound effects at actions and payoff, two-pass loudness/true peak checks, frame contact sheet + visual review, full 1080×1920 30 fps output within Telegram's limit.
4. Verify each real style with a short fixture before enabling it as a production-quality renderer. No scraping reference videos or reusing copyrighted art without appropriate rights.

## Development & docs

`npm test` exercises Worker request flow with SQLite and fake Telegram/GitHub endpoints. `python -m unittest discover -s tests -p 'test_*.py'` tests the renderer and private Kaggle kernel generation; requires Pillow, requests, FFmpeg with Flite/eSpeak. No test sends live messages or incurs Kaggle sessions. See [official Kaggle kernels CLI](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md), [Telegram Bot API](https://core.telegram.org/bots/api), [Cloudflare Workers limits](https://developers.cloudflare.com/workers/platform/limits/) and [D1 docs](https://developers.cloudflare.com/d1/). This repo is independent of the existing local OpenClaw studio.
