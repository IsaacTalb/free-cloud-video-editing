import unittest

from studio.director import build_daniel_sleep_pc_plan, direct_job
from studio.schema import SchemaError, validate_plan


class DirectorSchemaTests(unittest.TestCase):
    def test_daniel_story_has_continuity_exhaustion_twist_and_silence(self):
        plan = build_daniel_sleep_pc_plan(style="blocky", fps=30)
        self.assertEqual(plan["style"], "blocky")
        self.assertEqual(plan["aspect"], "9:16")
        self.assertIn("daniel", plan["characters"])
        self.assertIn("roommate", plan["characters"])
        self.assertGreaterEqual(len(plan["shots"]), 8)

        # Verify Daniel's fatigue visibly escalates from fresh -> exhausted -> twist
        fatigues = []
        for s in plan["shots"]:
            for a in s["actors"]:
                if a["id"] == "daniel":
                    fatigues.append(a["fatigue"])
        self.assertEqual(fatigues[0], 0.0)
        self.assertGreaterEqual(max(fatigues), 0.95)

        # Verify intentional silence beat exists for punchline
        self.assertTrue(any(s.get("is_silent_beat") for s in plan["shots"]))

        # Verify restrained purposeful SFX cues
        sfx_assets = [c["asset"] for s in plan["shots"] for c in s["sfx"]]
        self.assertIn("keyboard_clicks", sfx_assets)
        self.assertIn("room_tone_quiet", sfx_assets)
        self.assertIn("door_click", sfx_assets)
        self.assertIn("silence", sfx_assets)

    def test_director_selects_daniel_plan_for_matching_prompt(self):
        job = {
            "id": "abcdef123456",
            "style": "blocky",
            "kind": "script",
            "prompt": "In town, sleep was sold for coins. Daniel wanted a computer. He sold his nights. He bought a computer. Soon he was exhausted. His roommate had the sleep. The roommate would not wake.",
        }
        plan = direct_job(job, target_fps=30)
        self.assertEqual(plan["title"], "Daniel Sold His Sleep for a Gaming PC")
        actual = " ".join(s["narration"] for s in plan["shots"] if not s["is_silent_beat"])
        self.assertEqual(actual, job["prompt"])
        self.assertTrue(plan["shots"][-1]["is_silent_beat"])

    def test_schema_rejects_untrusted_code_and_bad_bounds(self):
        plan = build_daniel_sleep_pc_plan()
        bad = {**plan, "shots": [{**plan["shots"][0], "location": "../../etc/passwd"}]}
        with self.assertRaises(SchemaError):
            validate_plan(bad)

        bad_char = {**plan, "characters": {"bad-id!": plan["characters"]["daniel"]}}
        with self.assertRaises(SchemaError):
            validate_plan(bad_char)

        bad_hex = {**plan, "characters": {"daniel": {**plan["characters"]["daniel"], "shirt": "javascript:alert(1)"}}}
        with self.assertRaises(SchemaError):
            validate_plan(bad_hex)

        bad_dur = {**plan, "shots": [{**plan["shots"][0], "duration": 999}]}
        with self.assertRaises(SchemaError):
            validate_plan(bad_dur)

    def test_stickman_actions_and_companion_reaction_are_script_specific(self):
        prompt = "A boy walks into a shop. He types on a keyboard. His friend is shocked."
        for style in ("stickman", "stickman-pop", "stickman-retro"):
            plan = direct_job({"style":style,"kind":"script","prompt":prompt})
            shots=plan["shots"]
            self.assertEqual(" ".join(s["narration"] for s in shots),prompt)
            self.assertEqual(shots[0]["actors"][0]["pose"],"walk")
            self.assertEqual(shots[1]["actors"][0]["pose"],"sit_type")
            self.assertEqual(shots[2]["actors"][1]["expression"],"shocked")
            self.assertEqual(shots[2]["actors"][0]["expression"],"curious")

    def test_all_15_styles_direct_cleanly(self):
        styles = [
            "blocky", "mechanical", "physics", "noir", "hybrid", "map",
            "parallax", "whiteboard", "paint", "deadpan", "puzzle", "editorial",
            "stickman", "stickman-pop", "stickman-retro",
        ]
        for st in styles:
            plan = direct_job({"style": st, "kind": "script", "prompt": "A gear drives a spinning top near a room door."})
            self.assertEqual(plan["style"], st)
            self.assertGreaterEqual(len(plan["shots"]), 1)


if __name__ == "__main__":
    unittest.main()
