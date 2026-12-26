# Studio release status

This follows Antigravity's commit `fbc3120`. No live Kaggle push, Gemini request, Telegram send, or Worker deploy is performed during tests.

| Step | State |
|---|---|
| 1. Shot director/schema | Implemented. Preserves submitted narration instead of replacing matching story scripts; disallows silent truncation. |
| 2. Three.js WebGL engine and rigs | Implemented; original articulated block characters visibly render under SwiftShader. |
| 3. Blocky pilot and audio | Implemented; visual choreography, narration-duration-based timing, separated voice/SFX, sparse action cues, and strict opt-in Gemini verification. Offline fixtures only for audio tests. |
| 4. Render and inspect Daniel | All ten representative 360×640 frames rendered and inspected locally. Full silent 37.6-second pilot added to browser CI. |
| 5. Other eleven style renderers | Topic-aware 3D/2D procedural style upgrades, original props and explicit-only figures. 2D browser checks and subject-selection unit tests. All-style browser smoke in CI; these are still prototypes. |
| 6. Private Kaggle packaging | Reproducible hashed code-only archive, compressed job/voice/plan, browser bootstrap, exact shot/voice validation and honest QA. Runtime installation opt-in. Real Kaggle execution still requires an owner-approved job. |
| 7. Test and release | Offline Node/Python tests and real browser visual CI; see Actions for results. |

## Remaining limitations

- Software WebGL is considerably slower than hardware rendering; draft first, and measure actual Kaggle throughput before switching to full HD.
- Original procedural props and deterministic subject rules are finite, not arbitrary AI-generated assets. Scientific diagrams and maps are illustrative. Word highlighting uses estimated timing, not forced alignment.
- Real private Kaggle runtime and Telegram delivery using the new studio, and actual Gemini voice quality, need a fresh owner-approved job. Provider keys are never transferred to Kaggle.
- Existing 2D renderer remains an explicit `legacy` opt-in, never a hidden fallback.

## Offline Kaggle runtime

An optional private runtime dataset packages Linux Python 3.13 wheels and Playwright Chromium. Its archive is checked before extraction; dependencies install via a local wheelhouse with no index. The build workflow validates the runtime on a clean Linux Python environment; the actual Kaggle environment and Telegram output still require an owner-approved test. No live render or Gemini request is needed to build the pack.

## Production narration change

KittenTTS 2 Nano INT8 English is the only speech engine selected by the live Kaggle relay. Historical Gemini fixture code remains for local regression tests, but no Gemini secrets or configuration are passed to render Actions. The separate voice runtime pack uses open model files and wheels, not repository model weights. The release smoke workflow tests the male and female voices with local ONNX CPU inference; live Kaggle speech/render remains unverified.

## Telegram render list

Draft replies contain owner-only inline approval/cancel buttons. The paginated render list displays drafts and active jobs by script summary, supports one-tap approval, refresh and status, and preserves the same D1 limits and deduplication. Deploy verifies the existing webhook enables callback queries and registers a private command menu without replacing unrelated webhooks.

Short `/new <style> [voice:male] <story>` commands now default to script mode, with explicit errors for missing narration, unknown styles, unsupported voices and overlong scripts. Multiline text is preserved, and tests exercise draft creation through clickable list selection and exact runner claim.
