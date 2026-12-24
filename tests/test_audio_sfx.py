import tempfile
import unittest
from pathlib import Path
import numpy as np

from runner.gemini_voice import VoiceError, verify_voice_selection
from studio.audio.mixer import build_multitrack_mix, estimate_word_chunks, _write_wav_mono
from studio.audio.sfx_library import CATEGORIES, SAMPLE_RATE, ensure_builtin_library, resolve_asset_path
from studio.director import build_daniel_sleep_pc_plan


class AudioSfxTests(unittest.TestCase):
    def test_builtin_sfx_library_has_provenance_and_all_categories(self):
        with tempfile.TemporaryDirectory() as tmp:
            sfx_dir = Path(tmp) / "sfx"
            manifest = ensure_builtin_library(sfx_dir)
            self.assertGreaterEqual(len(manifest["assets"]), 10)
            present_cats = {a["category"] for a in manifest["assets"].values()}
            for cat in CATEGORIES:
                self.assertIn(cat, present_cats, f"Missing SFX category: {cat}")
            for aid, meta in manifest["assets"].items():
                self.assertTrue(meta["authorized"])
                self.assertIn("license", meta)
                self.assertIn("source", meta)
                self.assertIsNotNone(resolve_asset_path(aid, sfx_dir))

    def test_multitrack_mixer_keeps_separate_tracks_and_silences_punchline(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            sfx_dir = Path(tmp) / "sfx"
            ensure_builtin_library(sfx_dir)
            plan = build_daniel_sleep_pc_plan(fps=24)
            # Shorten shots strictly for fast deterministic unit test
            for s in plan["shots"]:
                s["duration"] = 1.2
                for c in s["sfx"]:
                    c["at"] = min(c["at"], 0.3)
                    c["duration"] = min(c.get("duration", 0.5), 1.0)
            # Synthetic test speech pulse (non-silent) for spoken shots only
            shot_wavs = []
            for i, s in enumerate(plan["shots"]):
                if s.get("is_silent_beat"):
                    shot_wavs.append(None)
                else:
                    wp = Path(tmp) / f"sp_{i}.wav"
                    t = np.arange(int(SAMPLE_RATE * 0.6)) / SAMPLE_RATE
                    _write_wav_mono(wp, 0.25 * np.sin(2 * np.pi * 220 * t))
                    shot_wavs.append(wp)

            cue_sheet = build_multitrack_mix(plan, shot_wavs, out, sfx_dir=sfx_dir)
            self.assertTrue((out / "narration.wav").is_file())
            self.assertTrue((out / "sfx.wav").is_file())
            self.assertTrue((out / "mix.wav").is_file())
            self.assertTrue((out / "audio_cue_sheet.json").is_file())
            self.assertTrue(cue_sheet["loudness"]["no_clipping"])
            self.assertGreaterEqual(len(cue_sheet["sfx_cues"]), 5)

    def test_speech_timed_caption_chunks_stay_ordered(self):
        text = "In Daniel's town, you can sell your sleep for cash."
        chunks = estimate_word_chunks(text, start_s=0.1, speech_dur_s=2.8)
        self.assertGreaterEqual(len(chunks), 2)
        for i in range(1, len(chunks)):
            self.assertGreaterEqual(chunks[i]["start"], chunks[i - 1]["end"] - 0.01)

    def test_gemini_never_silently_falls_back(self):
        with self.assertRaises(VoiceError):
            verify_voice_selection(None, network=False, env={"ENABLE_GEMINI_TTS": "true"})
        with self.assertRaises(VoiceError):
            verify_voice_selection({"model": "fake-tts", "voice": "Charon"}, env={})
        meta = verify_voice_selection({"model": "gemini-3.8-flash-tts", "voice": "Charon"}, env={"ENABLE_GEMINI_TTS": "true"})
        self.assertEqual(meta["engine"], "gemini-tts")
        self.assertEqual(meta["model"], "gemini-3.8-flash-tts")
        self.assertFalse(meta["fallback"])


if __name__ == "__main__":
    unittest.main()
