"""Private JSON lines worker for the relocatable Kitten Python 3.12 process."""
from __future__ import annotations
import contextlib
import json
import os
import sys
from pathlib import Path
from studio.kitten_voice import KittenSpeech

def respond(message):
    print(json.dumps(message), flush=True)

def main():
    try:
        with contextlib.redirect_stdout(sys.stderr):
            voice = KittenSpeech(sys.argv[1], sys.argv[2])
        respond({"metadata": voice.metadata})
        for line in sys.stdin:
            action = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                duration = voice.synthesize(action["text"], Path(action["dest"]))
            respond({"duration": duration})
    except Exception as exc:
        # Provider/model source is trusted and never receives credentials; log
        # the exception type only, avoiding private script text in diagnostics.
        print("Kitten runtime error:", type(exc).__name__, file=sys.stderr, flush=True)
        if os.getenv("KITTEN_SMOKE") == "1":
            import traceback
            traceback.print_exc()
        respond({"error": "Kitten synthesis failed"})
        sys.exit(1)
if __name__ == "__main__":
    main()
