"""Offline frame tests: no model, network, or audio generation."""
import json
import unittest
from pathlib import Path
import renderer

class VisualStyleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=Path(__file__).resolve().parent
        paths=[root/"styles.json",root.parent/"src"/"styles.json"]
        cls.styles=json.loads(next(p for p in paths if p.is_file()).read_text())

    def test_distinct_supported_styles(self):
        self.assertEqual(len(self.styles),12)
        variants={s["preview"] for s in self.styles.values()}
        self.assertEqual(len(variants),12)
        images=set()
        for variant in variants:
            with self.subTest(variant=variant):
                a=renderer.frame("A robot buys a hat.",0,2,.25,360,640,variant)
                b=renderer.frame("A robot buys a hat.",0,2,.75,360,640,variant)
                self.assertEqual(a.size,(360,640))
                self.assertNotEqual(a.tobytes(), b.tobytes())
                self.assertEqual(a.tobytes(), renderer.frame("A robot buys a hat.",0,2,.25,360,640,variant).tobytes())
                images.add(a.tobytes())
        self.assertEqual(len(images),12)

    def test_topic_changes_subject_not_just_caption(self):
        self.assertEqual(renderer.subject_ids("A robot buys a hat."),["robot","hat"])
        self.assertEqual(renderer.subject_ids("It asks for a raise."),["money"])
        self.assertEqual(renderer.subject_ids("A spinning top rolls past a gear."),["top","gear"])
        self.assertEqual(renderer.subject_ids("A fish discovers a car."),["fish","car"])
        self.assertEqual(renderer.subject_ids("The invisible policy surprised everybody."),[])
        a=renderer.frame("A robot buys a hat.",0,2,.5,360,640,"cartoon").crop((0,110,360,414))
        b=renderer.frame("It asks for a raise.",0,2,.5,360,640,"cartoon").crop((0,110,360,414))
        self.assertNotEqual(a.tobytes(),b.tobytes())

    def test_honest_unknown_and_legacy_variants(self):
        for variant in ("blueprint","mechanism","cartoon","parallax"):
            self.assertEqual(renderer.frame("An unfamiliar abstract concept.",0,1,.25,360,640,variant).size,(360,640))

if __name__=="__main__":
    unittest.main()
