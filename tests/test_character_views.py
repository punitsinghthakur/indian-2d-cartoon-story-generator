import unittest
from PIL import ImageOps
from cartoon.views.character_views import PROFILES,validate_assets,source,sprite,select_view,side_kinematics,phase_from_path
from cartoon.catalog.asset_registry import registry
from cartoon.story.walk_path import state
from cartoon.scene.render import draw_frame
from cartoon.rigs.rigging import length,sub
NAME='char_kid_boy'
def actor(view='auto',name=NAME):
    return {'asset':name,'x':.2,'y':.9,'height':.6,'action':'walk','character_view':view,'walk_quality':'multi_view','walk_path':{'start':0,'end':1,'points':[[.2,.9,.6],[.8,.9,.6]]}}
def story(a):
    return {'scenes':[{'background':'bg_village_day','duration':4,'actors':[a]}]}
class CharacterViewTests(unittest.TestCase):
    def test_source_art_and_three_distinct_views(self):
        validate_assets(NAME)
        self.assertEqual(set(PROFILES[NAME]),{'front','side','back'})
        self.assertNotEqual(source(NAME,'front').tobytes(),source(NAME,'back').tobytes())
    def test_path_heading_selects_all_directions(self):
        a=actor()
        for pts,expected in [([[.2,.9,.6],[.8,.9,.6]],('side','right')),([[.8,.9,.6],[.2,.9,.6]],('side','left')),([[.5,.5,.3],[.5,.9,.6]],('front','right')),([[.5,.9,.6],[.5,.5,.3]],('back','right'))]:
            a['walk_path']['points']=pts
            s=state(a,2,4,1280,720)
            self.assertEqual(select_view({**a,'_walk_state':s}),expected)
    def test_side_mirror_and_flat_stance(self):
        r,x,y=sprite(NAME,'side',320,'right',12,16);l,X,Y=sprite(NAME,'side',320,'left',12,16)
        self.assertEqual(ImageOps.mirror(r).tobytes(),l.tobytes());self.assertEqual(x+X,r.width);self.assertEqual(y,Y)
        for q in range(48):
            _,legs,_=side_kinematics(q/48,1.)
            for pose,target,stance in legs:
                if stance:self.assertLess(length(sub(pose[2],target)),.15)
    def test_preflight_rejects_non_registered_view_actions_and_quality(self):
        for a in (actor('back','char_farmer_male'),actor('wrong'),{**actor('front'),'action':'gesture'},{**actor('side'),'held_props':[{'hand':'right','asset':'prop_bucket'}]},{**actor('front'),'walk_quality':'natural_gait'}):
            self.assertIn('unsupported_character_view',{e['code'] for e in registry().preflight(story(a))['errors']})
        self.assertTrue(registry().preflight(story(actor()))['ready_to_render'])
    def test_real_production_frame_changes_by_view(self):
        frames=[]
        for view in ('front','side','back'):
            a=actor(view);s=story(a)['scenes'][0]
            frames.append(draw_frame(s,1.75,640,360).tobytes())
        self.assertEqual(len(set(frames)),3)
if __name__=='__main__':unittest.main()
