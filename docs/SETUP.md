# Bot installation and privacy

For new 3D studio runtime settings, see [README](../README.md).

## Telegram commands

- Send plain narration directly (defaults to paint comedy).
- `/styles` — list all 15 creative briefs.
- `/new blocky [voice:male] Your story here.` — shorter script command; the `script` keyword is optional.
- `/new physics script Why a spinning top stays upright...` — exact script.
- `/new paint scenes A chicken enters a courtroom.\nThe judge is a fox.` — put each narrated beat on a new line.
- `/new noir idea A fictional detective discovers a missing painting` — local-model story idea, requires optional model configuration.
- Tap **Render this draft** on the bot reply to explicitly approve just that draft.
- `/renders` (or `/render` without an ID) — a paginated list of drafts and active jobs. Tap a named draft to queue it; active jobs open status. Each approval still respects the original limits.
- `/render <id>` — manual alternative.
- `/status` or `/status <id>` — current state.
- `/cancel <id>` — cancel a draft or queued job; running Kaggle notebooks must be checked in Kaggle.

The job ID is not secret; the script stays in D1 and the private Kaggle notebook, not the public Actions log or dispatch payload. The bot sends only to its configured owner. The cap is 3 active jobs, 12 attempts in a rolling 24-hour window (including failed and uncertain jobs), 90 seconds per preview, under 49 MB per MP4. GitHub Actions serializes jobs; stale running jobs become needs_review, never auto-render again. A failed or uncertain send is not automatically repeated. Review the private notebook before submitting a replacement job. D1 completed/draft job data expires after 7 days; private Kaggle notebooks and Telegram messages remain until you delete them separately.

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
   - Required narration: attach the private [KittenTTS 2 Nano English voice pack](KITTEN_TTS.md) and set `KAGGLE_KITTEN_DATASET`. No API key, no network narration, no voice fallback.
   - If Kaggle cannot access PyPI or install Chromium, attach a private [offline runtime dataset](OFFLINE_RUNTIME.md) using `KAGGLE_RUNTIME_DATASET`. No online package installation or extra token is required for studio rendering.
   - Optional idea mode: `KAGGLE_MODEL_DATASET` (owner/dataset-slug of an authorized model snapshot), `KAGGLE_MODEL_PATH` (absolute directory under /kaggle/input with model/tokenizer), `KAGGLE_GPU=true` only if your quota permits. Models load offline with trust_remote_code disabled. No weights or access tokens go into this public repo. The model needs a supported chat template and sufficient Kaggle memory. Review generated narration and factual claims.
5. Register Telegram only after setup. From the repo, install requests into a virtual environment then run `python runner/setup_telegram.py https://YOUR-WORKER.workers.dev`. Enter the same Telegram token and webhook secret at the hidden prompts. The helper refuses to replace a different existing webhook unless explicitly requested, but cannot detect a bot already connected through polling. Confirm this is your dedicated video bot before registering. Check `/start` in your private bot. The setup script enables message and callback updates. On existing bots, the Worker deploy verifies the matching webhook, enables inline callbacks without dropping pending updates, and updates the owner-only Telegram command menu.
6. First acceptance (after runtime configuration): send `/new paint script A robot buys a hat. It asks for a raise.` -> tap **Render this draft**. In Actions, inspect **Kaggle video relay**. In Kaggle verify the new notebook is private and completes. Receive the playable MP4 via Telegram, then check the final `/status`. If the Worker is configured but jobs stay queued, check the repository Actions token/workflow permission and cron. Do not retry a running or uncertain job blindly.

### Deploy from GitHub instead of your laptop

Create the dedicated D1 database in Cloudflare first and copy its ID. Add repository Actions variables `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_D1_ID`, and secrets `CLOUDFLARE_API_TOKEN` (scoped to the correct account, Worker scripts and D1 edit), `TELEGRAM_WEBHOOK_SECRET`, `DISPATCH_PAT` (the fine-grained Actions token), plus the secrets in step 4. Run **Deploy Cloudflare Worker** from Actions manually on main. This runs migrations only against the explicitly configured database and does not register the Telegram webhook automatically. Copy the verified Worker URL into `WORKER_URL`, then follow step 5. Never enable a paid plan for this workflow. Do not reuse a GP production D1 binding.

