"""Keep royal profiles and protected devotional icon behaviour regression-safe."""
import unittest,hashlib,copy,tempfile
from pathlib import Path
from PIL import ImageChops
from cartoon.catalog.asset_registry import registry,AssetRegistry,write_json
from cartoon.rigs.royal_rig_profiles import ROYAL_HUMANS,ROYAL_SHA256
from cartoon.rigs.village_rig import source,capabilities,pose_source,expressions
from cartoon.scene.ritual_prop_motion import PROFILES,source as flame_source,pose as flame_pose
from cartoon.scene.render import read_story,draw_frame
ROOT=Path(__file__).resolve().parents[1]

class RoyalRigTests(unittest.TestCase):
    def test_individual_profiles_and_capability_limits(self):
        r=registry()
        for name,p in ROYAL_HUMANS.items():
            a=r.entry(name)
            self.assertEqual(a['renderer'],'village_rig')
            self.assertEqual(source(name).size,p['size'])
            self.assertEqual(hashlib.sha256((ROOT/'assets'/p['file']).read_bytes()).hexdigest(),ROYAL_SHA256[name])
            self.assertEqual(set(a['actions']),capabilities(name))
            self.assertEqual(set(a['expressions']),expressions(name))
            self.assertEqual(capabilities(name),{'idle','talk','gesture','walk','nod'})
    def test_motion_and_speech_patches_change_pixels(self):
        for name in ROYAL_HUMANS:
            idle,*_=pose_source(name,'idle',0,0,0,0)
            for act in ('talk','walk','gesture','nod'):
                im,cov,area,_=pose_source(name,act,9,12,4 if act=='talk' else 0,0)
                self.assertNotEqual(im.tobytes(),idle.tobytes())
                self.assertGreaterEqual(cov,.60)
                self.assertGreaterEqual(area,.28)
    def test_prince_mouth_repair_preserves_skin_tone(self):
        from cartoon.rigs.village_rig import expansion_face
        name='char_prince';src=source(name);p=ROYAL_HUMANS[name]
        repaired=expansion_face(src,name,1,0,'neutral')
        # The area beneath the lip should remain skin rather than a copied
        # black jaw-outline pixel.
        for x,y in p['mouth_samples']:
            self.assertGreater(src.getpixel((x,y))[0],220)
        self.assertGreater(repaired.getpixel((115,115))[0],200)
    def test_flame_base_and_horizontal_bounds_are_fixed(self):
        for name,(_,size,cx,base,radius,_) in PROFILES.items():
            src=flame_source(name)
            im,area=flame_pose(name,9)
            self.assertNotEqual(im.tobytes(),src.tobytes())
            self.assertEqual(im.crop((0,base,*size)).tobytes(),src.crop((0,base,*size)).tobytes())
            self.assertEqual(im.crop((0,0,cx-radius,base)).tobytes(),src.crop((0,0,cx-radius,base)).tobytes())
            self.assertGreaterEqual(area,.75)
    def test_flame_must_be_registered(self):
        a=copy.deepcopy(registry().entry('prop_clay_diya'))
        a['prop_motion']='arbitrary'
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'manifest.json';write_json(p,{'schema_version':1,'assets':[a]})
            with self.assertRaisesRegex(ValueError,'unsupported or redirected prop motion'):AssetRegistry(p,ROOT/'assets')
    def test_stories_preflight_and_unsupported_grips(self):
        r=registry()
        for n in ('royal-devotional-acting','royal-devotional-dialogue'):
            s=read_story(ROOT/'scripts'/f'{n}.json')
            self.assertTrue(r.preflight(s)['ready_to_render'])
        scene={'background':'bg_royal_court','duration':3,'actors':[{'asset':'char_king','x':.5,'y':.9,'height':.5,'action':'hold','held_props':[{'asset':'prop_puja_thali','height':.2,'hand':'right'}]}],'speech':[]}
        self.assertFalse(r.preflight({'scenes':[scene]})['ready_to_render'])

if __name__=='__main__':unittest.main()
