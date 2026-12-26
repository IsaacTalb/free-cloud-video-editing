"""Real CPU-only, offline smoke test with original neutral fixture text."""
import sys
import tempfile
import wave
from pathlib import Path

from studio.kitten_voice import PortableKittenSpeech, install_voice_pack

model = install_voice_pack(Path(sys.argv[1]))

with tempfile.TemporaryDirectory() as tmp:
    results = []
    for choice in ("Danny", "Grace"):
        engine = PortableKittenSpeech(model, choice)
        path = Path(tmp) / (choice + ".wav")
        duration = engine.synthesize("The little robot opened the door and found a book.", path)
        with wave.open(str(path), "rb") as wav:
            assert wav.getframerate() == 48000 and wav.getnchannels() == 1
            samples = wav.readframes(wav.getnframes())
        assert duration > 0.5 and samples
        engine.close()
        results.append(samples)
        print(choice, "CPU voice OK", round(duration, 2))
    assert results[0] != results[1], "Distinct voices must produce different audio."
