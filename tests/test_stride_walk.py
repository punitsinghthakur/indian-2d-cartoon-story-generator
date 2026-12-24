import copy,math,unittest
from pathlib import Path
from PIL import ImageChops
from cartoon.catalog.asset_registry import registry
from cartoon.story.walk_path import state,phase,validate
from cartoon.rigs.stride_rig import PROFILES,pose_source,kinematics,foot_motion,STANCE
from cartoon.scene.render import read_story,draw_frame
from cartoon.rigs.village_rig import arm_pose,arm_joints
ROOT=Path(__file__).resolve().parents[1]
def actor():
    return {'asset':'char_father_modern','action':'walk','x':.75,'y':.48,'height':.12,'facing':'left','walk_path':{'start':.1,'end':.9,'points':[[.75,.48,.12],[.67,.62,.23],[.34,.93,.53]]}}
class StrideTests(unittest.TestCase):
    def test_catalog_capability(self):
        r=registry()
        for n in PROFILES:
            self.assertEqual(r.inspect(n)['status'],'ready')
            self.assertEqual(set(r.entry(n)['actions']),{'idle','walk'})
    def test_path_validation(self):
        r=registry();a=actor();sc={'background':'bg_village_path','duration':8,'actors':[a]}
        self.assertTrue(r.preflight({'scenes':[sc]})['ready_to_render'])
        for patch in ({'asset':'char_mother_modern'},{'action':'idle'},{'end_x':.1},{'beats':[]},{'walk_path':{'start':.8,'end':.1,'points':a['walk_path']['points']}},{'walk_path':{'start':0,'end':1,'points':[[.7,.48,.12],[.3,.9,.55]]}},{'walk_path':{'start':0,'end':1,'points':[[.75,.48,.12],[.3,.9,True]]}}):
            bad=copy.deepcopy(sc);bad['actors']=[{**a,**patch}]
            self.assertIn('invalid_walk_path',{e['code'] for e in r.preflight({'scenes':[bad]})['errors']})
    def test_path_state_depth_and_stop(self):
        a=actor();p0=state(a,0,8,960,540);p1=state(a,4,8,960,540);p2=state(a,8,8,960,540)
        self.assertEqual(p0['action'],'idle');self.assertEqual(p2['action'],'idle')
        self.assertLess(p0['height'],p1['height']);self.assertLess(p1['height'],p2['height'])
        self.assertEqual(p2,state(a,8,8,1920,1080))
        self.assertAlmostEqual(p2['x'],.34);self.assertAlmostEqual(p2['y'],.93)
        self.assertGreater(p2['distance_heights'],p1['distance_heights'])
    def test_articulated_poses_change_contact_valid(self):
        for name in PROFILES:
            a,o,e=pose_source(name,0,16);b,_,_=pose_source(name,20,16)
            self.assertNotEqual(a.tobytes(),b.tobytes());self.assertGreater(o,.14);self.assertLess(e,1.5)
            for q in range(48):
                delta,legs,arms=kinematics(name,q/48,1)
                self.assertTrue(any(x[2] for x in legs))
                self.assertTrue(all(math.dist(dst[-1],target)<1.5 for dst,target,stance in legs if stance))
    def test_counter_swing(self):
        name='char_school_boy'
        def dx(side):return arm_pose(name,'walk',.25,1,side)[2][0]-arm_joints(name,side)[2][0]
        self.assertLess(dx('left')*dx('right'),0)
    def test_true_shoulder_range_not_wrist_only(self):
        for n,p in PROFILES.items():
            poses=[kinematics(n,q/48,1)[2] for q in range(48)]
            for i,a in enumerate(p['arms']):
                self.assertGreaterEqual(a['cuff']-a['bones'][0][1],35)
                elbow=[v[i][1][0]-v[i][0][0] for v in poses]
                self.assertGreater(max(elbow)-min(elbow),.10*p['size'][1])
                # Opposite elbows must visibly travel, not just wrists.
                self.assertGreater(math.dist(poses[0][i][1],poses[24][i][1]),.10*p['size'][1])
    def test_advanced_walk_quality_gate(self):
        r=registry();a=actor();a['walk_quality']='full_shoulder'
        sc={'background':'bg_village_path','duration':8,'actors':[a]}
        self.assertTrue(r.preflight({'scenes':[sc]})['ready_to_render'])
        a['asset']='char_school_boy'
        self.assertIn('unsupported_walk_quality',{e['code'] for e in r.preflight({'scenes':[sc]})['errors']})
        a['asset']='farmer'
        self.assertTrue(r.preflight({'scenes':[sc]})['ready_to_render'])
    def test_actual_sample_and_old_rigs(self):
        s=read_story(ROOT/'scripts/walking-perspective-showcase.json')
        for sc in s['scenes']:
            a=draw_frame(sc,sc['duration']*.3,320,180);b=draw_frame(sc,sc['duration']*.7,320,180)
            self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
        read_story(ROOT/'scripts/perspective-walking-story.json')
if __name__=='__main__':unittest.main()
