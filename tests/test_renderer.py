import json, tempfile, unittest
from pathlib import Path
import renderer
from runner import bridge
class RenderTest(unittest.TestCase):
    def setUp(self):
        self.job={"id":"abcdef123456","style":"paint","kind":"script","prompt":"A robot buys a hat. It asks for a raise.","profile":{"preview":"cartoon","direction":"cartoon comedy"}}
    def test_all_profiles_make_motion_frames(self):
        styles=json.loads(Path("src/styles.json").read_text())
        self.assertEqual(len(styles),15)
        for name,style in styles.items():
            a=renderer.frame("One beat.",0,1,.1,360,640,style["preview"])
            b=renderer.frame("One beat.",0,1,.8,360,640,style["preview"])
            self.assertNotEqual(a.tobytes(),b.tobytes(),name)
    def test_private_kernel_data_not_code(self):
        self.job["prompt"]="'; print('not executable')\n"
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            ref=bridge.make_kernel(self.job,folder,"test-owner")
            meta=json.loads((folder/"kernel-metadata.json").read_text())
            source=(folder/"render.py").read_text()
            compile(source,"render.py","exec")
            self.assertTrue(meta["is_private"])
            self.assertFalse(meta["enable_internet"])
            self.assertNotIn(self.job["prompt"],source)
            self.assertEqual(ref,"test-owner/cloud-video-abcdef123456")
    def test_render_actual_mp4(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            report=renderer.render(self.job,out,width=360,height=640,fps=12)
            self.assertGreater(report["duration"],1)
            self.assertTrue(report["verified_decode"])
            self.assertTrue((out/"video.mp4").is_file())
if __name__=="__main__":unittest.main()
