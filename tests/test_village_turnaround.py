import unittest
from PIL import ImageOps
from cartoon.views.character_views import ART,source,pose_source,sprite,select_view,phase_from_path,validate_assets
from cartoon.catalog.asset_registry import registry
from cartoon.rigs.village_turnaround_rigs import RIGS,kinematics
from cartoon.rigs.rigging import length,sub
from cartoon.story.walk_path import state
class VillageTurnaroundTests(unittest.TestCase):
    def test_all_five_sources_and_mirror(self):
        for name in ART:
            validate_assets(name)
            self.assertEqual(len({source(name,v).tobytes() for v in ART[name]}),3)
            r,x,y=sprite(name,'side',300,'right',8,16)
            l,X,Y=sprite(name,'side',300,'left',8,16)
            self.assertEqual(ImageOps.mirror(r).tobytes(),l.tobytes())
            self.assertEqual(x+X,r.width)
    def test_all_paths_and_legacy_capability(self):
        for name in ART:
            for pts,expected in [([[.2,.9,.6],[.8,.9,.6]],('side','right')),([[.8,.9,.6],[.2,.9,.6]],('side','left')),([[.5,.5,.3],[.5,.9,.6]],('front','right')),([[.5,.9,.6],[.5,.5,.3]],('back','right'))]:
                act=dict(asset=name,action='walk',character_view='auto',walk_quality='multi_view',x=pts[0][0],y=pts[0][1],height=pts[0][2],walk_path=dict(start=0,end=1,points=pts))
                st=state(act,2,4,1280,720)
                self.assertEqual(select_view({**act,'_walk_state':st}),expected)
                self.assertTrue(0<=phase_from_path(st,name)<1)
                self.assertTrue(registry().preflight({'scenes':[{'background':'bg_village_day','duration':4,'actors':[act]}]})['ready_to_render'])
    def test_explicit_profile_stance(self):
        for name,c in RIGS.items():
            for q in range(48):
                _,poses,_=kinematics(name,q/48,1)
                for pose,target,stance in poses:
                    if c['leg'] and stance:self.assertLess(length(sub(pose[2],target)),.15)
    def test_real_village_view_change(self):
        for name in ART:
            for v in ART[name]:
                p0=pose_source(name,v,0,16)[0]
                p1=pose_source(name,v,12,16)[0]
                self.assertNotEqual(p0.tobytes(),p1.tobytes())
