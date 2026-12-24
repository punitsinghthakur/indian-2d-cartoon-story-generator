import copy,hashlib,unittest
from pathlib import Path
from PIL import Image,ImageChops
from cartoon.catalog.asset_registry import registry
from tools.import_city_pack import PACKS,stage
from cartoon.scene.vehicle_motion import PROFILES,position,sprite,source,pose
from cartoon.scene.render import read_story,draw_frame
from cartoon.voice.voice_settings import voice_plan
ROOT=Path(__file__).resolve().parents[1]

class CityPackTests(unittest.TestCase):
    def test_catalog(self):
        r=registry()
        for ids in PACKS.values():
            for n in ids:
                a=r.entry(n);self.assertEqual(r.inspect(n)['status'],'ready')
                self.assertEqual(hashlib.sha256(r.safe_path(a['file']).read_bytes()).hexdigest(),a['art_sha256'])
        self.assertGreaterEqual(r.stats()['ready'],128)
    def test_motion_schema(self):
        r=registry();p={'asset':'veh_car_sedan','x':.1,'y':.9,'height':.22,'motion':{'end_x':.9,'start':.1,'end':.9}}
        sc={'background':'bg_city_street','duration':5,'props':[p]}
        self.assertTrue(r.preflight({'scenes':[sc]})['ready_to_render'])
        for patch in ({'motion':{}},{'motion':{'end_x':.1,'start':0,'end':1}},{'motion':{'end_x':.8,'start':.8,'end':.2}},{'motion':{'end_x':.8,'start':True,'end':1}},{'facing':'left'},{'asset':'prop_matka'}):
            bad=copy.deepcopy(sc);bad['props']=[{**p,**patch}]
            self.assertIn('invalid_vehicle_motion',{e['code'] for e in r.preflight({'scenes':[bad]})['errors']})
    def test_position(self):
        p={'x':.1,'motion':{'end_x':.9,'start':.25,'end':.75}}
        self.assertEqual(position(p,0,8),(.1,0.,'right'))
        self.assertAlmostEqual(position(p,4,8)[0],.5)
        self.assertAlmostEqual(position(p,8,8)[0],.9)
        self.assertEqual(position(p,8,8),position(p,7,8))
    def test_hubs(self):
        for name,(_,_,wheels,_) in PROFILES.items():
            a=source(name);b=pose(name,(17,)*len(wheels))
            self.assertEqual(a.getchannel('A').tobytes(),b.getchannel('A').tobytes())
            self.assertEqual(a.tobytes()==b.tobytes(),not bool(wheels))
    def test_sample_coverage_and_actual_movement(self):
        r=registry();story=read_story(ROOT/'scripts/city-family-vehicles-showcase.json')
        report=r.preflight(story)
        self.assertTrue(report['ready_to_render'])
        self.assertTrue(set().union(*map(set,PACKS.values()))<={a['id'] for a in report['requirements']})
        for sc in story['scenes']:
            self.assertEqual(draw_frame(sc,sc['duration']*.5,640,360).size,(640,360))
        sc=story['scenes'][0];self.assertIsNotNone(ImageChops.difference(draw_frame(sc,.7,640,360),draw_frame(sc,3.5,640,360)).getbbox())
    def test_static_family_no_unmeasured_acting(self):
        r=registry();sc={'background':'bg_modern_house_living','duration':3,'actors':[{'asset':'char_mother_modern','x':.4,'y':.9,'height':.5,'action':'walk'}]}
        self.assertFalse(r.preflight({'scenes':[sc]})['ready_to_render'])
        story=read_story(ROOT/'scripts/city-family-story.json')
        self.assertTrue(all(l['character']=='narrator' for scene in voice_plan(story) for l in scene))
    def test_import_refuses_existing(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'sheet.png';Image.new('RGB',(1672,941)).save(p)
            with self.assertRaises(FileExistsError):stage({'city_a':p})
if __name__=='__main__':unittest.main()
