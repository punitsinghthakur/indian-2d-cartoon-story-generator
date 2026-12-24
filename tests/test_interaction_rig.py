import copy, unittest
from PIL import ImageChops,ImageOps
from cartoon.catalog.asset_registry import ROOT,registry,read_json
from cartoon.rigs.village_rig import PROFILES,arm_joints,arm_pose,pose_source,grip_socket,village_sprite
from cartoon.rigs.animal_rig import PROFILES as ANIMALS,pose_source as animal_pose,animal_sprite,foot_offsets
from cartoon.story.choreography import village_sockets
from cartoon.rigs.rigging import length,sub
from cartoon.scene.render import draw_frame

class InteractionRigTests(unittest.TestCase):
    def test_both_cuff_roots_and_bones(self):
        for n,p in PROFILES.items():
            for side in ('left','right'):
                o=arm_joints(n,side);d=arm_pose(n,'gesture',.38,1,side)
                self.assertEqual(o[0],d[0]);self.assertGreater(length(sub(o[2],d[2])),10)
                for k in (0,1):self.assertAlmostEqual(length(sub(o[k+1],o[k])),length(sub(d[k+1],d[k])),places=6)
    def test_held_socket_is_on_actual_palm_and_mirrors(self):
        for n,p in PROFILES.items():
            h=p['size'][1]
            for side in ('left','right'):
                held=(side,);im,*_=pose_source(n,'gesture',9,12,0,0,held=held)
                x,y=grip_socket(n,h,'right','gesture',9,12,side,held);X,Y=grip_socket(n,h,'left','gesture',9,12,side,held)
                self.assertGreaterEqual(im.getpixel((x,y))[3],128);self.assertEqual(x+X,im.width);self.assertEqual(y,Y)
    def test_attachment_schema_and_unsupported_grip(self):
        s=read_json(ROOT/'scripts/village-interaction-showcase.json')
        self.assertTrue(registry().preflight(s)['ready_to_render'])
        for patch in ({'asset':'prop_matka'},{'hand':'third'},{'height':.9},{'asset':'unknown_prop'}):
            t=copy.deepcopy(s);t['scenes'][0]['actors'][0]['held_props'][0].update(patch)
            self.assertFalse(registry().preflight(t)['ready_to_render'])
        t=copy.deepcopy(s);p=t['scenes'][0]['actors'][0]['held_props'];p.append(copy.deepcopy(p[0]))
        self.assertFalse(registry().preflight(t)['ready_to_render'])
        t=copy.deepcopy(s);t['scenes'][0]['actors'][-1]['held_props']=p[:1]
        self.assertFalse(registry().preflight(t)['ready_to_render'])
    def test_attachment_changes_render_and_follows_actor_movement(self):
        scene=read_json(ROOT/'scripts/village-interaction-showcase.json')['scenes'][0];a=scene['actors'][0]
        x=village_sockets(a,1,scene,200,640)['right'];X=village_sockets(a,3,scene,200,640)['right']
        self.assertEqual(x,X) # stable pose in sprite space; world transform follows actor
        no=copy.deepcopy(scene);no['actors'][0].pop('held_props')
        self.assertIsNotNone(ImageChops.difference(draw_frame(scene,2,640,360),draw_frame(no,2,640,360)).getbbox())
    def test_domestic_animals_actual_gait_and_mirror(self):
        for n in ANIMALS:
            e=registry().entry(n);self.assertEqual(e['renderer'],'domestic_rig');self.assertEqual(set(e['actions']),{'idle','walk'});self.assertEqual(registry().inspect(n)['status'],'ready')
            im,area,conn=animal_pose(n,'walk',0,12);im2,_,_=animal_pose(n,'walk',18,12)
            self.assertGreaterEqual(area,.30);self.assertGreaterEqual(conn,.9975);self.assertNotEqual(im.tobytes(),im2.tobytes())
            self.assertGreaterEqual(sum(abs(y)<1e-7 for _,y in foot_offsets(n,.8,1)),2)
            r,x,y=animal_sprite(n,180,'right','walk',9,12);l,X,Y=animal_sprite(n,180,'left','walk',9,12)
            self.assertEqual(x+X,r.width);self.assertEqual(y,Y);self.assertEqual(ImageOps.mirror(r).tobytes(),l.tobytes())
    def test_animal_speaker_rejected(self):
        s=read_json(ROOT/'scripts/village-interaction-showcase.json')
        s['scenes'][0]['speech']=[{'speaker':'ani_dog','start':.1,'end':1.,'text':'hello'}]
        self.assertFalse(registry().preflight(s)['ready_to_render'])
    def test_new_dialogue_and_existing_voice_story(self):
        for name in ('scripts/village-water-dialogue.json','examples/gaon-ki-neki-village-interaction.json'):
            self.assertTrue(registry().preflight(read_json(ROOT/name))['ready_to_render'])
        before=read_json(ROOT/'examples/gaon-ki-neki-village-rig.json');after=read_json(ROOT/'examples/gaon-ki-neki-village-interaction.json')
        self.assertEqual([s['speech'] for s in before['scenes']],[s['speech'] for s in after['scenes']])
