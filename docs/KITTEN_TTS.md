# Offline KittenTTS 2 Nano English narration

The active Telegram cloud relay now uses only [KittenTTS 2 Nano INT8](https://huggingface.co/KittenML/kitten-tts-2-nano), pinned to revision `0843ae614780b04e4260c91b601e374c4b81250d` with KittenML SDK 0.9.9. The English ONNX model is 17.4 MB; the complete offline pack is larger because it includes the voices, local English G2P files and Python wheels. ONNX inference uses CPU; The voice pack contains an isolated portable Python 3.12 environment with CPU PyTorch for English text processing, because Misaki does not support Kaggle's Python 3.13. No GPU is needed for speech. Model/voice packs have Apache-2.0 licensing; dependency wheels retain their own licenses. This pack includes English only, not Burmese or the other supported Nano languages.

## One-time setup

1. Open Actions → **Build offline KittenTTS voice pack**. Download the successful run's `kitten-tts-2-nano-english-portable` artifact.
2. Extract only the downloaded ZIP. Upload the two root files `kitten-nano-english.tar.gz.pack` and `kitten-nano-english.tar.gz.sha256` (do not extract or rename the `.pack`) to a new **private** Kaggle dataset named e.g. `kitten-tts-2-nano-english`.
3. In GitHub Settings → Secrets and variables → Actions → Repository variables add `KAGGLE_KITTEN_DATASET=isaactalb/kitten-tts-2-nano-english` (use your actual dataset slug). Keep the existing `KAGGLE_RUNTIME_DATASET`, `RENDER_ENGINE=studio`, and `RENDER_QUALITY=draft`. No Worker redeployment or secret required.
4. Existing Gemini variables/secrets are ignored by the render workflow and may be removed in GitHub settings if you no longer use them.

## Choose the voice in Telegram

- `/new blocky script [voice:male] A student bought a gaming computer.` — Danny
- `/new blocky script [voice:female] A student bought a gaming computer.` — Grace
- Named English voices: Danny, Max, Otis, Vincent, Grace, Eleanor, Martha, Serena, Iris, Edith.
- If unspecified, use Danny or the `KITTEN_TTS_VOICE` repository variable. Prefix selection applies to the entire job; it is excluded from spoken narration. Approve the new job with `/render <id>`. No silent fallback or quota retry.

Speech quality and pronunciation should be reviewed before publication. The first test verifies the actual Kaggle runtime; GitHub's pack validation alone cannot prove Kaggle's system libraries are compatible. Check private `kaggle kernels logs` if the job fails.

If you downloaded the earlier tar.gz release, convert it locally: `python -m runner.prepare_kaggle_pack path/to/kitten-nano-english.tar.gz --output voice-upload`. Upload only the `.pack` and `.sha256` files.
