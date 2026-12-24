"""V0.4.9 art, effect placement and natural dialogue regression coverage."""
import copy,hashlib,json,unittest,tempfile
from pathlib import Path
from PIL import Image,ImageChops
from cartoon.catalog.asset_registry import registry,read_json
from cartoon.scene.atmosphere import apply_item,world_effects,scene_atmosphere,effect_strength
from cartoon.scene.living_effects import LIVING_EFFECTS,DISTORTIONS
from cartoon.story.natural_performance import natural_pose
from qa.living_effects_qa import fixture
from tools.import_rural_living_pack import IDS,stage
from cartoon.scene.render import read_story,draw_frame
from cartoon.story.choreography import village_parameters
ROOT=Path(__file__).resolve().parents[1]

class LivingEffectsTests(unittest.TestCase):
    def test_reviewed_new_bg_and_all_effects_ready(self):
        r=registry()
        for n in IDS:
            a=r.entry(n);p=r.safe_path(a["file"])
            self.assertEqual(r.inspect(n)["status"],"ready")
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),a["art_sha256"])
            with Image.open(p) as im:self.assertEqual(im.size,(832,468))
        for n in LIVING_EFFECTS:
            a=r.entry(n);self.assertEqual(r.inspect(n)["status"],"ready");self.assertIsNone(a["file"])
        self.assertGreaterEqual(r.stats()["ready"],108)
    def test_reject_bad_effect_schema(self):
        r=registry()
        good={"asset":"vfx_water_splash","region":[.2,.3,.4,.5],"window":[.2,.7],"layer":"behind","intensity":.8}
        scene={"background":"bg_village_day","duration":4,"effects":[good],"actors":[]}
        self.assertTrue(r.preflight({"scenes":[scene]})["ready_to_render"])
        for patch in ({"region":[.9,.1,.2,.3]},{"region":[0,0,True,.3]},{"window":[.7,.2]},{"layer":"unknown"},{"intensity":float('nan')},{"x":.5},{"asset":"vfx_screen_shake"}):
            bad=copy.deepcopy(scene);bad["effects"]=[{**good,**patch}]
            self.assertIn("invalid_effect",{e["code"] for e in r.preflight({"scenes":[bad]})["errors"]})
    def test_effect_region_and_time_window(self):
        r=registry();im=fixture((320,180))
        item={"asset":"vfx_fire","region":[.25,.25,.5,.5],"window":[.2,.8],"intensity":.8,"layer":"behind"}
        sc={"effects":[item],"duration":4}
        self.assertEqual(world_effects(im,sc,.1,r).tobytes(),im.tobytes())
        self.assertEqual(scene_atmosphere(im,sc,2,r).tobytes(),im.tobytes())
        out=world_effects(im,sc,2,r)
        self.assertNotEqual(out.tobytes(),im.tobytes())
        bbox=ImageChops.difference(out.convert("RGB"),im.convert("RGB")).getbbox()
        self.assertGreaterEqual(bbox[0],80);self.assertGreaterEqual(bbox[1],45)
        self.assertLessEqual(bbox[2],240);self.assertLessEqual(bbox[3],135)
        self.assertEqual(world_effects(im,sc,3.9,r).tobytes(),im.tobytes())
    def test_natural_performance_only_registered_correct_speaker(self):
        r=registry();a={'asset':'char_school_boy','x':.3,'y':.9,'height':.4,'performance':'natural','beats':[{'at':0,'action':'idle'}]}
        b={'asset':'char_school_girl','x':.7,'y':.9,'height':.4,'performance':'natural','beats':[{'at':0,'action':'idle'}]}
        sc={'actors':[a,b],'duration':6,'background':'bg_village_school_ext','_speech_activity':[{'character':a['asset'],'start':.1,'end':3.,'envelope':[.2]*27+[.9]*46,'hz':25}]}
        self.assertTrue(r.preflight({'scenes':[sc]})['ready_to_render'])
        self.assertEqual(village_parameters(a,1.5,sc,120,640)[1],'talk')
        self.assertEqual(village_parameters(b,.8,sc,120,640)[1],'idle')
        rx=[natural_pose(b,sc,.1*q,'idle',0,0,0)[0] for q in range(20,30)]
        self.assertIn('nod',rx)
        sc['actors'][0]['asset']='char_lord_jagannath';sc['actors'][0]['action']='idle'
        self.assertIn('invalid_performance',{e['code'] for e in r.preflight({'scenes':[sc]})['errors']})
    def test_sample_stories_preflight_and_visual(self):
        r=registry()
        for n in ('rural-living-effects-showcase','rural-living-dialogue'):
            s=read_story(ROOT/'scripts'/f'{n}.json');report=r.preflight(s);self.assertTrue(report['ready_to_render'])
            refs={x['id'] for x in report['requirements']}
            self.assertTrue(set(IDS)<=refs)
            if 'showcase' in n:self.assertTrue(LIVING_EFFECTS<=refs)
            for sc in s['scenes']:
                self.assertEqual(draw_frame(sc,sc['duration']*.6,320,180).size,(320,180))
    def test_rural_import_refuses_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'sheet.png';Image.new("RGB",(1600,900),'orange').save(path)
            with self.assertRaises(FileExistsError):stage(path)
if __name__=='__main__':unittest.main()
