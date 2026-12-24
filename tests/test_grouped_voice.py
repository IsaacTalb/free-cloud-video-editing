"""Quota-conserving grouped voice transport: offline, no API calls."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import io, wave, base64, subprocess, json

import numpy as np
from runner.gemini_voice import group_spoken_shots, prepare_tracks, VoiceError
from studio.pipeline import narration_layout, align_group
from studio.audio.mixer import build_multitrack_mix, _read_wav_mono, _write_wav_mono
from studio.audio.sfx_library import SAMPLE_RATE


def shot(i, text, speaker="narrator", silent=False):
    return {"id": f"shot_{i:02d}", "narration": text, "speaker": speaker,
            "is_silent_beat": silent, "duration": 1.0, "lead_pause":0.08,
            "hold_tail":0.2, "sfx":[], "voice_direction": "Story narration"}


class GroupedVoiceTests(unittest.TestCase):
    def plan(self):
        return {"characters":{"friend":{"voice":"Puck"}},
                "shots":[shot(1,"A student bought a computer."),
                         shot(2,"He stayed up all night."),
                         shot(3,"The next day he was tired."),
                         shot(4,"",silent=True),
                         shot(5,"His friend laughed.",speaker="friend"),
                         shot(6,"He went back home.")]}
    def test_merges_three_and_preserves_silence_and_speaker(self):
        p=self.plan()
        groups=group_spoken_shots(p,"blocky","Charon")
        self.assertEqual(len(groups),3)
        self.assertEqual([len(g["segments"]) for g in groups],[3,1,1])
        self.assertEqual(groups[1]["voice"],"Puck")
        self.assertEqual(groups[0]["text"],"\n".join(s["narration"] for s in p["shots"][:3]))
        self.assertEqual(narration_layout(p["shots"],groups)[0][0],2)

    def test_exact_text_or_intentional_pause_mismatch_rejected(self):
        p=self.plan()
        groups=group_spoken_shots(p,"blocky","Charon")
        merged={**groups[0],"segments":groups[0]["segments"]+groups[1]["segments"],
                "text":groups[0]["text"]+"\n"+groups[1]["text"]}
        with self.assertRaisesRegex(VoiceError,"silence"):
            narration_layout(p["shots"],[merged,groups[2]])
        groups[0]["segments"][0]["text"]="different narration"
        with self.assertRaises(VoiceError):
            narration_layout(p["shots"],groups)

    def test_continuous_clip_crosses_visual_cuts(self):
        shots=self.plan()["shots"][:3]
        # Fixed synthetic PCM test data; not delivered as audio or a video.
        samples=np.tile(np.array([0.2, -0.2],dtype=np.float32), SAMPLE_RATE*3)
        duration=align_group(shots,0,2,samples,24,0.0)
        self.assertGreaterEqual(duration,6.28)
        self.assertEqual(len(shots),3)
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            voice=tmp/"test.wav"
            _write_wav_mono(voice,samples)
            # Test the actual mixer without generating or resolving any SFX assets.
            with patch("studio.audio.mixer.ensure_builtin_library",return_value={"assets":{}}):
                build_multitrack_mix({"shots":shots},[voice,None,None],tmp,voice_group_ends={0:2})
            pcm=_read_wav_mono(tmp/"narration.wav")
            cut=round(shots[0]["duration"]*SAMPLE_RATE)
            self.assertGreater(np.max(np.abs(pcm[cut-100:cut+100])),0.1)
            self.assertGreater(np.mean(np.abs(pcm[cut+100:cut+1000])),0.1)
            # Both visual boundaries retain the original full-duration speech.
            self.assertGreater(np.mean(np.abs(pcm[int(5.5*SAMPLE_RATE):int(5.9*SAMPLE_RATE)])),0.1)
            self.assertLess(abs(len(pcm)/SAMPLE_RATE-duration),0.001)

    def test_mocked_provider_requests_reduce_and_transcript_roundtrips(self):
        plan=self.plan()
        raw=io.BytesIO()
        with wave.open(raw,"wb") as wav:
            wav.setparams((1,2,24000,0,"NONE","not compressed"))
            wav.writeframes(b"\x01\x00"*12000)
        reply=Mock(status_code=200)
        reply.json.return_value={"status":"completed","steps":[{"type":"model_output","content":[{
            "type":"audio","mime_type":"audio/wav","data":base64.b64encode(raw.getvalue()).decode()}]}]}
        post=Mock(return_value=reply)
        job={"kind":"script","style":"blocky"}
        env={"ENABLE_GEMINI_TTS":"true","GEMINI_API_KEY":"fixture-not-real"}
        bundle=prepare_tracks(job,env,post,shot_plan=plan,clock=lambda:0,sleep=Mock())
        self.assertEqual(post.call_count,3)
        self.assertEqual(len(narration_layout(plan["shots"],bundle["tracks"])),3)
        self.assertEqual(post.call_args_list[0].kwargs["json"]["input"][0]["content"][0]["text"],
                         "\n".join(s["narration"] for s in plan["shots"][:3]))
        post.reset_mock()
        bundle=prepare_tracks(job,{**env,"GEMINI_TTS_GROUP_SHOTS":"false"},post,shot_plan=plan,clock=lambda:0,sleep=Mock())
        self.assertEqual(post.call_count,5)
        self.assertEqual(len(narration_layout(plan["shots"],bundle["tracks"])),5)

    def test_pipeline_mixes_group_audio_and_muxes_all_scenes(self):
        from studio.director import direct_job
        from studio.pipeline import render_studio_job
        job={"id":"abcdef123456","kind":"script","style":"paint",
             "prompt":"A student owns a book. He reads it at home. A friend arrives."}
        plan=direct_job(job,target_fps=12)
        for s in plan["shots"]:
            s["sfx"]=[]
        groups=group_spoken_shots(plan,job["style"],"Charon")
        self.assertEqual(len(groups),1)
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            wav=root/"fixture.wav"
            # Synthetic non-speech PCM test fixture, not user-facing audio.
            _write_wav_mono(wav,np.tile(np.array([0.15,-0.15],dtype=np.float32),SAMPLE_RATE*3))
            mp3=root/"fixture.mp3"
            subprocess.run(["ffmpeg","-y","-v","error","-i",str(wav),"-b:a","48k",str(mp3)],check=True,timeout=30)
            group={**groups[0],"mp3":base64.b64encode(mp3.read_bytes()).decode(),"duration":6.0}
            voice={"model":"gemini-3.8-flash-tts","voice":"Charon","verified":True,"tracks":[group]}
            def capture(**kw):
                duration=kw["plan"]["total_duration"]
                frames=round(duration*kw["fps"])
                subprocess.run(["ffmpeg","-y","-v","error","-f","lavfi","-i",
                    f"color=c=black:s={kw['width']}x{kw['height']}:r={kw['fps']}",
                    "-frames:v",str(frames),"-c:v","libx264","-pix_fmt","yuv420p",str(kw["video_only_path"])],check=True,timeout=30)
                return {"mode":"fixture","webgl_renderer":"none","render_seconds":0,"frames":frames,"frames_per_second":0,"ms_per_frame":0,"use_gpu":False,"console_errors":[]}
            with patch("studio.pipeline.capture_plan_to_video",side_effect=capture),patch("studio.audio.mixer.ensure_builtin_library",return_value={"assets":{}}):
                qa=render_studio_job(job,root/"out",shot_plan=plan,width=180,height=320,fps=12,voice_bundle=voice)
            self.assertTrue(qa["verified_decode"])
            self.assertEqual(qa["gemini_requests"],1)
            self.assertEqual(qa["speech_scene_count"],3)
            self.assertLessEqual(qa["av_sync_delta_ms"],100)
            actual=json.loads((root/"out"/"shot_plan.json").read_text())
            self.assertEqual([s["narration"] for s in actual["shots"]],[s["narration"] for s in plan["shots"]])

    def test_daniel_fixture_call_reduction_and_optional_unbatched(self):
        from studio.director import build_daniel_sleep_pc_plan
        p=build_daniel_sleep_pc_plan()
        groups=group_spoken_shots(p,"blocky","Charon")
        spoken=sum(bool(s["narration"]) and not s["is_silent_beat"] for s in p["shots"])
        self.assertLess(len(groups),spoken)
        self.assertEqual(sum(len(g["segments"]) for g in groups),spoken)
        # Preflight rejects a too-low cap before a provider call.
        post=Mock()
        with self.assertRaisesRegex(VoiceError,"narration blocks"):
            prepare_tracks({"kind":"script","style":"blocky"},{"ENABLE_GEMINI_TTS":"true","GEMINI_API_KEY":"fixture","GEMINI_TTS_MAX_REQUESTS":"1"},post,shot_plan=p)
        post.assert_not_called()

if __name__=="__main__":
    unittest.main()
