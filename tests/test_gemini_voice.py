import base64, io, json, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import Mock
import requests
from runner import bridge, gemini_voice
import renderer

def fixture_wav():
    # Fixed, non-speech PCM fixture for format validation only; never delivered to a user.
    b=io.BytesIO()
    with wave.open(b,"wb") as w:
        w.setparams((1,2,24000,0,"NONE","not compressed"))
        w.writeframes(b"\x01\x00"*12000)
    return b.getvalue()

class GeminiTest(unittest.TestCase):
    def setUp(self):
        self.job={"id":"abcdef123456","kind":"script","style":"paint","prompt":"A robot buys a hat. It asks for a raise.","profile":{"preview":"cartoon","direction":"comedy"},"run_token":"private-relay-token"}
        self.env={"ENABLE_GEMINI_TTS":"true","GEMINI_API_KEY":"test-not-a-real-key"}
    def response(self):
        r=Mock(status_code=200)
        r.json.return_value={"status":"completed","steps":[{"type":"model_output","content":[{"type":"audio","mime_type":"audio/wav","data":base64.b64encode(fixture_wav()).decode()}]}]}
        return r
    def test_opt_in_budget_and_idea_reject_before_request(self):
        post=Mock()
        self.assertIsNone(gemini_voice.prepare_tracks(self.job,{},post))
        with self.assertRaises(gemini_voice.VoiceError):gemini_voice.prepare_tracks(self.job,{**self.env,"GEMINI_TTS_MAX_REQUESTS":"1"},post)
        with self.assertRaises(gemini_voice.VoiceError):gemini_voice.prepare_tracks({**self.job,"kind":"idea"},self.env,post)
        post.assert_not_called()
    def test_rate_limit_and_ambiguous_failure_never_retry(self):
        post=Mock(return_value=Mock(status_code=429))
        with self.assertRaisesRegex(gemini_voice.VoiceError,"quota"):gemini_voice.prepare_tracks(self.job,self.env,post)
        post.assert_called_once()
        post=Mock(side_effect=requests.Timeout)
        with self.assertRaisesRegex(gemini_voice.VoiceError,"uncertain"):gemini_voice.prepare_tracks(self.job,self.env,post)
        post.assert_called_once()
    def test_real_audio_transfer_and_render_fixture(self):
        post=Mock(return_value=self.response())
        bundle=gemini_voice.prepare_tracks(self.job,self.env,post,clock=lambda:0,sleep=Mock())
        self.assertEqual(post.call_count,2)
        for index,call in enumerate(post.call_args_list):
            self.assertEqual(call.args[0],gemini_voice.ENDPOINT)
            self.assertEqual(call.kwargs["headers"]["x-goog-api-key"],self.env["GEMINI_API_KEY"])
            self.assertFalse(call.kwargs["json"]["store"])
            self.assertEqual(call.kwargs["json"]["input"][0]["content"][0]["text"],bundle["tracks"][index]["text"])
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            bridge.make_kernel(self.job,d,"test-owner",voice_bundle=bundle,engine="legacy")
            source=(d/"render.py").read_text()
            compile(source,"render.py","exec")
            self.assertNotIn(self.env["GEMINI_API_KEY"],source)
            self.assertNotIn(self.job["run_token"],source)
            meta=json.loads((d/"kernel-metadata.json").read_text())
            self.assertTrue(meta["is_private"]);self.assertFalse(meta["enable_internet"])
            # Execute notebook source in isolated namespace, redirecting the final render to test output.
            source=source[:source.rfind("render(JOB,")]
            scope={};exec(compile(source,"render.py","exec"),scope)
            self.assertEqual(scope["VOICE"],bundle)
            out=d/"out"
            report=scope["render"](scope["JOB"],out,width=360,height=640,fps=12,voice_bundle=scope["VOICE"])
            self.assertEqual(report["voice"],"Gemini Charon")
            self.assertTrue(report["verified_decode"])
            self.assertTrue((out/"video.mp4").is_file())
    def test_request_pacing_and_rate_limit_stops_without_key_rotation(self):
        now=[0.0]
        sleeps=[]
        def sleep(seconds):
            sleeps.append(seconds)
            now[0]+=seconds
        limit=Mock(status_code=429)
        limit.json.return_value={"error":{"message":"raw private value", "details":[
            {"@type":"type.googleapis.com/google.rpc.QuotaFailure","violations":[{"quotaId":"GenerateRequestsPerMinutePerProjectPerModel"}]},
            {"@type":"type.googleapis.com/google.rpc.RetryInfo","retryDelay":"15.2s"}]}}
        post=Mock(side_effect=[self.response(),limit])
        with self.assertRaisesRegex(gemini_voice.VoiceError,"per-minute project rate limit reached.*16s.*not retried") as caught:
            gemini_voice.prepare_tracks(self.job,self.env,post,clock=lambda:now[0],sleep=sleep)
        self.assertNotIn("raw private value",str(caught.exception))
        self.assertEqual(sleeps,[31.0])
        self.assertEqual(post.call_count,2)
        self.assertTrue(all(c.kwargs["headers"]["x-goog-api-key"]==self.env["GEMINI_API_KEY"] for c in post.call_args_list))
    def test_daily_quota_and_invalid_pacing(self):
        resp=Mock(status_code=429)
        resp.json.return_value={"error":{"details":[{"@type":"type.googleapis.com/google.rpc.QuotaFailure",
            "violations":[{"quotaMetric":"generate_requests_per_model_per_day"}]}]}}
        self.assertIn("daily project quota",gemini_voice.quota_reason(resp))
        post=Mock()
        with self.assertRaisesRegex(gemini_voice.VoiceError,"GEMINI_TTS_RPM"):
            gemini_voice.prepare_tracks(self.job,{**self.env,"GEMINI_TTS_RPM":"0"},post)
        post.assert_not_called()
    def test_mismatched_tracks_fail_before_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,"does not match"):
                renderer.render(self.job,Path(tmp),voice_bundle={"tracks":[{"text":"wrong"}]})

class ProfileRefreshTest(unittest.TestCase):
    def test_latest_style_selected_with_existing_worker_payload(self):
        claimed={"style":"paint","profile":{"preview":"old"},"id":"abcdef123456","kind":"script","prompt":"A robot buys a hat."}
        actual=bridge.refresh_profile(claimed)
        self.assertEqual(actual["profile"]["preview"],"cartoon")
        self.assertEqual(actual["prompt"],claimed["prompt"])
        self.assertEqual(claimed["profile"]["preview"],"old")
