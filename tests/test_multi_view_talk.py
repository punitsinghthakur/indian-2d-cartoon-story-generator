import unittest
from PIL import ImageChops
from cartoon.catalog.asset_registry import registry
from cartoon.views.character_views import PROFILES,sprite
from cartoon.voice.lipsync import head_motion,line_shape,mouth_state,phrases,timeline
from cartoon.scene.render import draw_frame

def scene(name='char_kid_boy',view='front',text='आम पापा',speech=True,**extra):
    actor={'asset':name,'id':'bolne_wala','x':.5,'y':.95,'height':.8,'action':'talk','character_view':view,**extra}
    s={'background':'bg_village_day','duration':3,'actors':[actor],'speech':[{'speaker':'bolne_wala','text':text,'start':.2,'end':2.2}]}
    if speech:s['_speech_activity']=[{'character':'bolne_wala','start':.2,'end':2.2,'envelope':[.8]*50,'hz':25,'text':text}]
    return s

class HindiVisemeTests(unittest.TestCase):
    def shapes(self,text):return [v[:2] for p in phrases(text) for v in p]
    def test_labials_close_and_vowels_differ(self):
        self.assertEqual(self.shapes('मा')[0][0],0.)
        a,i,u=(self.shapes(v)[0] for v in 'आईऊ')
        self.assertGreater(a[0],i[0]);self.assertGreater(i[1],.8);self.assertLess(u[1],-.8)
    def test_schwa_deletion_and_conjuncts(self):
        self.assertEqual(len(self.shapes('कमल')),5)      # k-a-m-a-l
        self.assertEqual(len(self.shapes('चलना')),5)     # ch-a-l-n-aa
        self.assertEqual(len(self.shapes('नमस्ते')),7)     # n-a-m-a-s-t-e
        self.assertEqual(self.shapes('ज़रूर'),self.shapes('जरूर'))
    def test_punctuation_splits_and_empty_is_safe(self):
        self.assertEqual(len(phrases('हाँ, आओ। चलो!')),3)
        self.assertEqual(phrases('...'),());self.assertEqual(timeline('...',(.5,)*10,25),())
    def test_silence_closes_mouth_and_old_activity_still_works(self):
        line={'start':0,'end':2,'envelope':[.8]*20+[0]*10+[.8]*20,'hz':25,'text':'आ आ आ आ आ'}
        self.assertLess(line_shape(line,1.)[0],.05)
        self.assertGreater(line_shape({k:v for k,v in line.items() if k!='text'},.4)[0],.4)
    def test_only_the_speaker_moves(self):
        s=scene();self.assertIsNone(mouth_state(s,'someone',1.));self.assertEqual(head_motion(s,'someone',1.),(0.,0.))
        self.assertIsNotNone(mouth_state(s,'bolne_wala',1.));self.assertIsNone(mouth_state(s,'bolne_wala',2.8))

class MultiViewTalkTests(unittest.TestCase):
    def test_every_character_talks_in_front_and_side(self):
        for name in PROFILES:
            for view in ('front','side'):
                s=scene(name,view);self.assertTrue(registry().preflight({'scenes':[scene(name,view,speech=False)]})['ready_to_render'])
                talk=draw_frame(s,.9,640,360);quiet=draw_frame({**s,'_speech_activity':[]},.9,640,360)
                self.assertIsNotNone(ImageChops.difference(talk,quiet).getbbox(),(name,view))
    def test_rest_is_original_painted_pose(self):
        a=sprite('char_kid_girl','side',300,'right',0,0);b=sprite('char_kid_girl','side',300,'right',0,0,None,(0,0))
        self.assertEqual(a[0].tobytes(),b[0].tobytes())
        s=scene('char_kid_girl');self.assertEqual(draw_frame(s,2.8,640,360).tobytes(),draw_frame({**s,'_speech_activity':[]},2.8,640,360).tobytes())
    def test_walking_dialogue_and_auto_direction(self):
        path={'start':0,'end':1,'points':[[.2,.9,.6],[.7,.9,.6]]}
        extra=dict(action='walk',x=.2,y=.9,height=.6,walk_quality='multi_view',walk_path=path)
        s=scene('char_teacher_female','auto',**extra)
        self.assertTrue(registry().preflight({'scenes':[s]})['ready_to_render'])
        self.assertIsNotNone(ImageChops.difference(draw_frame(s,1.3,640,360),draw_frame({**s,'_speech_activity':[]},1.3,640,360)).getbbox())
    def test_unfinished_features_stay_blocked(self):
        for extra in ({'action':'gesture'},{'expression':'happy'},{'held_props':[{'asset':'prop_bucket_well','hand':'right','height':.2}]},{'character_view':'auto'}):
            s=scene(speech=False);s['actors'][0].update(extra)
            self.assertIn('unsupported_character_view',{e['code'] for e in registry().preflight({'scenes':[s]})['errors']},extra)
if __name__=='__main__':unittest.main()
