import json,tempfile,unittest
from pathlib import Path
from cartoon.voice import voice_batch
from cartoon.catalog.asset_registry import registry
from cartoon.scene.render import draw_frame,scene_frames
ROOT=Path(__file__).resolve().parents[1]
class LongStoryTests(unittest.TestCase):
    def test_batches_resume_and_skip_repeats(self):
        calls=[]
        with tempfile.TemporaryDirectory() as d:
            def fake(cmd,input,check,env):
                jobs=json.loads(input);calls.append(len(jobs))
                for j in jobs:voice_batch.cache_path(d,*j,'m').write_bytes(b'x')
            jobs=[(f'पंक्ति {i%12}','male',None) for i in range(20)]
            self.assertEqual(voice_batch.prepare(jobs,d,'m',5,fake),12);self.assertEqual(calls,[5,5,2])
            self.assertEqual(voice_batch.prepare(jobs,d,'m',5,fake),0);self.assertEqual(len(calls),3)
            self.assertNotEqual(voice_batch.cache_path(d,'क','male',None,'m'),voice_batch.cache_path(d,'क','female',None,'m'))
            with self.assertRaises(RuntimeError):voice_batch.prepare([('नई','male',None)],d,'m',5,lambda *a,**k:None)
    def test_parallel_frames_match_single_process(self):
        s={**json.loads((ROOT/'scripts/purani-haveli-ka-raaz.json').read_text(encoding='utf-8'))['scenes'][4],'duration':5.2}
        many=list(scene_frames(s,12,320,180,2));self.assertEqual(len(many),62)
        for n in (0,13,61):self.assertEqual(many[n],draw_frame(s,n/12,320,180).tobytes())
    def test_long_story_is_ready(self):
        s=json.loads((ROOT/'scripts/kuen-wali-dulhan.json').read_text(encoding='utf-8'))
        self.assertGreater(len(s['scenes']),30);self.assertTrue(registry().preflight(s)['ready_to_render'])
if __name__=='__main__':unittest.main()
