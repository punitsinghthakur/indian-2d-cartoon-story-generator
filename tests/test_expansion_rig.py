"""New scene-aware animation capabilities; preserve previous rig scope."""
import unittest,copy,hashlib
from PIL import ImageOps,ImageChops
from cartoon.catalog.asset_registry import registry,ROOT,read_json
from cartoon.rigs.expansion_rig_profiles import HUMANS,WILDLIFE,HUMAN_SHA256,WILDLIFE_SHA256
from cartoon.rigs.village_rig import pose_source,village_sprite,capabilities,arm_joints,arm_pose
from cartoon.rigs.animal_rig import pose_source as wild_pose,animal_sprite
from cartoon.rigs.rabbit_rig import pose_source as rabbit_pose,hop_height
from cartoon.story.choreography import directed_village_actor,directed_domestic_actor
from cartoon.voice.voice_settings import voice_plan
from cartoon.rigs.rigging import length,sub,alpha_connected_fraction
from cartoon.scene.render import read_story,draw_frame

class ExpansionRigTests(unittest.TestCase):
    def test_exact_art_capability_and_joint_coverage(self):
        r=registry()
        for name,p in HUMANS.items():
            entry=r.entry(name);self.assertEqual(set(entry['actions']),capabilities(name));self.assertEqual(entry['renderer'],'village_rig')
            self.assertEqual(hashlib.sha256(r.safe_path(entry['file']).read_bytes()).hexdigest(),HUMAN_SHA256[name])
            im,cov,area,_=pose_source(name,'gesture',9,12,0,0)
            self.assertGreaterEqual(cov,.60);self.assertGreaterEqual(area,.28)
            self.assertGreaterEqual(alpha_connected_fraction(im,p['neck']),.9975)
            for side in ('left','right'):
                src=arm_joints(name,side);dst=arm_pose(name,'gesture',.25,1,side)
                self.assertEqual(src[0],dst[0]);self.assertGreater(length(sub(src[-1],dst[-1])),3)
                for k in range(2):self.assertAlmostEqual(length(sub(src[k+1],src[k])),length(sub(dst[k+1],dst[k])),places=6)
            a,x,y=village_sprite(name,220,'right','gesture',9,12,0,0)
            b,X,Y=village_sprite(name,220,'left','gesture',9,12,0,0)
            self.assertEqual(x+X,a.width);self.assertEqual(y,Y);self.assertEqual(ImageOps.mirror(a).tobytes(),b.tobytes())
    def test_named_speaker_auto_voice_and_visual_mouth(self):
        for n,p in HUMANS.items():
            a={'asset':n,'id':'speaker','action':'idle','x':.4,'y':.9,'height':.55}
            sc={'background':'bg_school_classroom','duration':3,'actors':[a],'speech':[{'speaker':'speaker','text':'नमस्ते','start':.2,'end':2}], '_speech_activity':[{'character':'speaker','start':.2,'end':2,'envelope':[.8]*60,'hz':25}]}
            self.assertTrue(registry().preflight({'scenes':[sc]})['ready_to_render'])
            self.assertEqual(voice_plan({'scenes':[sc]})[0][0]['gender'],'female' if n=='char_school_girl' else 'male')
            sprite,*_,act,_shadow=directed_village_actor(a,.8,sc,200,640)
            self.assertEqual(act,'talk');self.assertEqual(directed_village_actor({**a,'id':'other'},.8,sc,200,640)[5],'idle')
            b,*_=pose_source(n,'talk',9,12,0,0);c,*_=pose_source(n,'talk',9,12,6,0)
            self.assertNotEqual(b.tobytes(),c.tobytes())
    def test_wildlife_and_rabbit_actual_motion(self):
        r=registry()
        for name in WILDLIFE:
            e=r.entry(name);self.assertEqual(e['renderer'],'wild_rig');self.assertEqual(set(e['actions']),{'idle','walk'})
            self.assertEqual(hashlib.sha256(r.safe_path(e['file']).read_bytes()).hexdigest(),WILDLIFE_SHA256[name])
            a,area,conn=wild_pose(name,'walk',0,12);b,*_=wild_pose(name,'walk',18,12)
            self.assertNotEqual(a.tobytes(),b.tobytes());self.assertGreaterEqual(area,.3);self.assertGreaterEqual(conn,.9975)
            i,x,y=animal_sprite(name,180,'right','walk',9,12);j,X,Y=animal_sprite(name,180,'left','walk',9,12)
            self.assertEqual(x+X,i.width);self.assertEqual(y,Y);self.assertEqual(ImageOps.mirror(i).tobytes(),j.tobytes())
        rabbit={'asset':'ani_rabbit','action':'jump','x':.5,'y':.9,'height':.3}
        sc={'background':'bg_forest_clearing','duration':4,'actors':[rabbit],'speech':[]}
        self.assertTrue(r.preflight({'scenes':[sc]})['ready_to_render'])
        self.assertLess(directed_domestic_actor(rabbit,1.47,sc,180,640)[4],-.01)
        self.assertEqual(directed_domestic_actor(rabbit,0,sc,180,640)[4],0)
        self.assertEqual(hop_height(0,1),0);self.assertEqual(hop_height(.9,1),0)
        a,*_=rabbit_pose('jump',4,12);b,*_=rabbit_pose('jump',18,12);self.assertNotEqual(a.tobytes(),b.tobytes())
    def test_unsupported_grip_translation_and_animal_speech_rejected(self):
        r=registry();s={'scenes':[{'background':'bg_school_classroom','duration':3,'actors':[{'asset':'char_school_boy','x':.4,'y':.9,'height':.5,'held_props':[{'asset':'prop_bucket_well','height':.2,'hand':'right'}]}],'speech':[]}]}
        self.assertFalse(r.preflight(s)['ready_to_render'])
        s['scenes'][0]['actors']=[{'asset':'ani_rabbit','x':.5,'end_x':.8,'y':.9,'height':.3,'action':'jump'}]
        self.assertFalse(r.preflight(s)['ready_to_render'])
        s['scenes'][0]['actors'][0].pop('end_x');s['scenes'][0]['speech']=[{'speaker':'ani_rabbit','text':'hello','start':0,'end':2}]
        self.assertFalse(r.preflight(s)['ready_to_render'])
    def test_new_story_coverage_and_render(self):
        for n in ('school-forest-temple-acting','school-forest-temple-acting-dialogue'):
            s=read_story(ROOT/f'scripts/{n}.json');report=registry().preflight(s)
            self.assertTrue(set(HUMANS)|set(WILDLIFE)|{'ani_rabbit'}<={a['id'] for a in report['requirements']})
            for sc in s['scenes']:
                self.assertIsNotNone(ImageChops.difference(draw_frame(sc,.7,640,360),draw_frame(sc,1.8,640,360)).getbbox())
