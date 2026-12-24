import json, tempfile, unittest
from pathlib import Path
from cartoon.scene import render
class RendererTests(unittest.TestCase):
    def test_preview_story_and_assets(self):
        story = render.read_story(render.ROOT / "scripts/gaon-ki-neki.json")
        self.assertEqual(sum(s["duration"] for s in story["scenes"]),60)
        for s in story["scenes"]:
            frame = render.draw_frame(s,5,640,360)
            self.assertEqual(frame.size,(640,360))
            self.assertGreater(len(frame.getcolors(640*360)),1000)
    def test_sprite_opacity(self):
        for name in render.ACTORS:
            alpha=render.picture(name+".png").getchannel("A")
            self.assertGreater(sum(alpha.histogram()[240:]),alpha.width*alpha.height*.20)
    def test_unknown_background(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"bad.json"
            p.write_text(json.dumps({"scenes":[{"background":"bad","duration":4}]}))
            with self.assertRaises(ValueError):render.read_story(p)
    def test_walk_timing(self):
        a={"asset":"farmer","action":"walk","start":2,"x":.1,"end_x":.7,"move_seconds":4}
        self.assertAlmostEqual(render.sample_actor(a,1,10)[1],.1)
        self.assertAlmostEqual(render.sample_actor(a,4,10)[1],.4)
        self.assertAlmostEqual(render.sample_actor(a,8,10)[1],.7)
if __name__=="__main__": unittest.main()
