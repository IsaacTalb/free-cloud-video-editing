import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from runner.bridge import make_kernel
from runner.add_reaction import register
from studio.audio.pacing import compact_pauses, prepare_narration, parse_speed
from studio.audio.mixer import _write_wav_mono
from studio.audio.sfx_library import SAMPLE_RATE
from studio.media import assets, prepare_sfx, overlay_reactions

class PacingMediaTests(unittest.TestCase):
    def test_sustained_gaps_only_and_tempo(self):
        sr=SAMPLE_RATE
        t=np.arange(sr//2)/sr
        tone=(.12*np.sin(2*np.pi*220*t)).astype(np.float32)
        original=np.concatenate([np.zeros(sr//3),tone,np.zeros(sr//2),tone,np.zeros(sr//3)])
        compact=compact_pauses(original)
        self.assertLess(len(compact),len(original)-sr//2)
        self.assertGreaterEqual(len(compact),len(tone)*2)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"speech.wav"
            _write_wav_mono(path,original)
            samples,removed=prepare_narration(path,1.4)
            self.assertGreater(removed,.8)
            self.assertLess(len(samples),len(compact)*.8)
            self.assertGreater(len(samples),len(compact)*.65)
            # FFT pitch remains near 220 Hz rather than speeding up the pitch.
            central=samples[sr//10:sr//3]
            hz=np.argmax(abs(np.fft.rfft(central)))*sr/len(central)
            self.assertAlmostEqual(hz,220,delta=8)
        for value in ("nan","inf","2", "0"):
            with self.assertRaises(ValueError):parse_speed(value)

    def test_matching_sfx_and_muted_reaction_overlay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            media=root/"media";media.mkdir()
            wav=media/"typing.wav";_write_wav_mono(wav,np.ones(4800,dtype=np.float32)*.05)
            card=media/"reaction.mp4"
            subprocess.run(["ffmpeg","-y","-v","error","-f","lavfi","-i","color=red:s=160x90:r=24:d=1",
                            "-c:v","libx264","-pix_fmt","yuv420p",str(card)],check=True)
            def meta(path,aid,kind,tags):
                return {"id":aid,"kind":kind,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                        "tags":tags,"source":"original test fixture","license":"test asset","approved":True}
            sfx=meta(wav,"user_keyboard","sfx",["typing"]);sfx.update(category="objects",replaces=["keyboard_clicks"])
            (media/"studio-media.json").write_text(json.dumps({"version":1,"assets":[sfx]}))
            register(media,card,"reaction_red",["surprised"],"original test fixture","test asset")
            reaction=json.loads((media/"studio-media.json").read_text())["assets"][1]
            plan={"shots":[{"id":"one","duration":2.0,"narration":"Typing, surprised.", "sfx":[{"asset":"keyboard_clicks","category":"objects","at":.2}]},
                           {"id":"two","duration":1.0,"narration":"Nothing here.", "sfx":[]}]}
            prepare_sfx(plan,media,root/"sfx")
            self.assertEqual(plan["shots"][0]["sfx"][0]["asset"],"user_keyboard")
            self.assertEqual(plan["shots"][1]["sfx"],[])
            video=root/"base.mp4"
            subprocess.run(["ffmpeg","-y","-v","error","-f","lavfi","-i","color=blue:s=360x640:r=24:d=3",
                            "-c:v","libx264","-pix_fmt","yuv420p",str(video)],check=True)
            output,cards=overlay_reactions(video,plan,media,root,360,640,24)
            self.assertEqual(len(cards),1);self.assertTrue(cards[0]["muted"])
            pixel=subprocess.check_output(["ffmpeg","-v","error","-ss","0.5","-i",str(output),
                    "-vf","crop=2:2:250:100,format=rgb24","-frames:v","1","-f","rawvideo","-"])
            self.assertGreater(pixel[0],pixel[2])
            duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(output)]))
            self.assertAlmostEqual(duration,3.0,delta=.05)
            reaction["sha256"]="0"*64
            (media/"studio-media.json").write_text(json.dumps({"version":1,"assets":[reaction]}))
            with self.assertRaisesRegex(ValueError,"checksum"):list(assets(media))

    def test_private_dataset_and_speed_passed_to_kernel(self):
        job={"id":"123456abcdef","style":"blocky","kind":"script","prompt":"A robot walks.","profile":{}}
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"NARRATION_SPEED":"1.4","KAGGLE_MEDIA_DATASET":"owner/media",
                "KAGGLE_RUNTIME_DATASET":"owner/browser","KAGGLE_INSTALL_BROWSER":"false"}):
            folder=Path(tmp);make_kernel(job,folder,"owner",kitten_dataset="owner/kitten",kitten_voice="Danny")
            source=(folder/"render.py").read_text()
            compile(source,"render.py","exec")
            self.assertIn("narration_speed=1.4, media_dir=MEDIA",source)
            info=json.loads((folder/"kernel-metadata.json").read_text())
            self.assertIn("owner/media",info["dataset_sources"]);self.assertFalse(info["enable_internet"])

if __name__=="__main__": unittest.main()
