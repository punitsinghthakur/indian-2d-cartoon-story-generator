import unittest
from cartoon.rigs.village_shoulders import PROFILES,bones,pose
from cartoon.rigs.village_rig import arm_joints,pose_source,cutout_depth_layers
from PIL import ImageOps
from cartoon.rigs.rigging import length,sub
from cartoon.catalog.asset_registry import registry

class VillageShoulderTests(unittest.TestCase):
    def test_full_arm_rotation_and_real_pixels(self):
        for n in PROFILES:
            for side in ('left','right'):
                a,b,c=bones(n,side);self.assertGreaterEqual(length(sub(a,arm_joints(n,side)[0])),24)
                p=pose(n,.25,1,side);q=pose(n,.75,1,side)
                self.assertGreater(length(sub(p[1],q[1])),.45*length(sub(b,a)))
                self.assertAlmostEqual(length(sub(p[1],p[0])),length(sub(b,a)),places=6)
                self.assertAlmostEqual(length(sub(p[2],p[1])),length(sub(c,b)),places=6)
            for q in (9,27):
                body,far,near,ov,area,dst=cutout_depth_layers(n,'walk',q,12,0,0)
                self.assertGreaterEqual(ov,.28)
                self.assertGreaterEqual(area,.18)
                self.assertEqual(dst,pose(n,q/36,1,'right'))
                im,*_=pose_source(n,'walk',q,12,0,0)
                self.assertGreater(im.getbbox()[3],0)
    def test_held_and_zero_walk_keep_old_cuff(self):
        for n in PROFILES:
            _,_,_,_,_,d=cutout_depth_layers(n,'walk',9,12,0,0,held=('right',))
            self.assertEqual(d[0],arm_joints(n,'right')[0])
            _,_,_,_,_,d=cutout_depth_layers(n,'walk',9,0,0,0)
            self.assertEqual(d[0],arm_joints(n,'right')[0])
    def test_gate_registers_only_supported_free_walk(self):
        for n in PROFILES:
            a={'asset':n,'action':'walk','x':.5,'y':.9,'height':.5,'walk_quality':'full_shoulder'}
            s={'scenes':[{'background':'bg_village_path','duration':4,'actors':[a]}]}
            self.assertTrue(registry().preflight(s)['ready_to_render'])
            a['action']='idle'
            self.assertIn('unsupported_walk_quality',{x['code'] for x in registry().preflight(s)['errors']})
if __name__=='__main__':unittest.main()
