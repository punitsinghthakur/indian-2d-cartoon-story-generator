import unittest,math
from PIL import ImageOps
from cartoon.rigs.village_gait import PROFILES,feet,forward_point,STANCE
from cartoon.rigs.village_rig import ALL_PROFILES,village_sprite
from cartoon.story.walk_path import cycle_ratio,state,phase
from cartoon.catalog.asset_registry import registry

class VillageGaitTests(unittest.TestCase):
    def test_distance_linked_sole_plant(self):
        for name,p in PROFILES.items():
            H=ALL_PROFILES[name]['size'][1]
            self.assertAlmostEqual(cycle_ratio(name)*H,p[5]/STANCE)
            for side,point in enumerate(p[9]):
                offset=.5 if side==0 else 0
                start=forward_point(name,.10+.05-offset,1,point)
                end=forward_point(name,.10+.55-offset,1,point)
                self.assertAlmostEqual(start[0]-end[0],p[5]*.5/STANCE,places=6)
                self.assertAlmostEqual(start[1],end[1],places=6)
                swing=forward_point(name,.10+.8-offset,1,point)
                self.assertAlmostEqual(point[1]-swing[1],p[6],places=6)
    def test_pelvis_and_knee_motion_and_mirror(self):
        for name,p in PROFILES.items():
            hip=(sum(p[3:5])/2,p[0]);a=forward_point(name,.22,1,hip);b=forward_point(name,.60,1,hip)
            self.assertGreater(math.dist(a,b),1)
            r,x,y=village_sprite(name,320,'right','walk',13,12,0,0)
            l,X,Y=village_sprite(name,320,'left','walk',13,12,0,0)
            self.assertEqual(ImageOps.mirror(r).tobytes(),l.tobytes())
            self.assertEqual((x+X,y),(r.width,Y))
    def test_natural_gait_quality_requires_unencumbered_path(self):
        for name in PROFILES:
            a={'asset':name,'action':'walk','x':.1,'y':.9,'height':.5,'walk_quality':'natural_gait','walk_path':{'start':0.,'end':1.,'points':[[.1,.9,.5],[.8,.9,.5]]}}
            s={'scenes':[{'background':'bg_village_path','duration':4,'actors':[a]}]}
            self.assertTrue(registry().preflight(s)['ready_to_render'])
            a.pop('walk_path')
            self.assertIn('unsupported_walk_quality',{x['code'] for x in registry().preflight(s)['errors']})
    def test_straight_path_clock_matches_world_distance(self):
        for n in PROFILES:
            a={'walk_path':{'start':0.,'end':1.,'points':[[.1,.9,.5],[.8,.9,.5]]}}
            for t in (.8,1.3,2.7):
                s=state(a,t,4,1280,720)
                projected=(s['x']-.1)*1280
                self.assertAlmostEqual(phase(n,projected,360,s),phase(n,projected,360),places=3)

if __name__=='__main__':unittest.main()
