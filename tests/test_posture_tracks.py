"""V0.4.4 contact lifecycle and source-space posture regression."""
import copy,json,unittest,tempfile
from pathlib import Path
from PIL import ImageChops,ImageOps
from cartoon.catalog.asset_registry import registry,ROOT,read_json
from cartoon.rigs.village_rig import (PROFILES,capabilities,expressions,pose_source,
    postured_arm_pose,arm_joints,grip_socket,village_sprite,facial_patch)
from cartoon.rigs.posture import forward_point,row_map,POSTURE_ACTIONS,SEATED
from cartoon.story.prop_tracks import active_state,actor_with_tracks,validate_contacts,state_contact
from cartoon.rigs.rigging import alpha_connected_fraction,length,sub
from cartoon.scene.render import read_story,draw_frame

class PostureTrackTests(unittest.TestCase):
    def setUp(self):
        self.story=read_json(ROOT/'scripts/village-prop-story.json')
    def test_pick_handoff_release_contacts_multiple_resolutions(self):
        for w,h in ((640,360),(960,540),(1280,720),(1920,1080)):
            rows=validate_contacts(self.story['scenes'][0],w,h)
            self.assertEqual(len(rows),3)
            self.assertEqual([(x['source'],x['destination']) for x in rows],[('ground','mohan'),('mohan','meera'),('meera','ground')])
            self.assertTrue(all(x['gap_px']<=x['tolerance_px'] for x in rows))
    def test_contact_survives_retimed_scene(self):
        scene=copy.deepcopy(self.story['scenes'][0])
        for duration in (2.5,4,6,12,20):
            scene['duration']=duration
            self.assertEqual(len(validate_contacts(scene,960,540)),3)
    def test_only_one_owner_and_ground_state(self):
        s=self.story['scenes'][0];tr=s['prop_tracks'][0]
        for p,owner in ((.05,None),(.19,'mohan'),(.50,'mohan'),(.60,'meera'),(.89,'meera'),(.94,None)):
            t=p*s['duration'];st=active_state(tr,t,s['duration'])
            self.assertEqual(st.get('actor'),owner)
            actors=[actor_with_tracks(a,s,t) for a in s['actors']]
            self.assertEqual(sum(bool(a['held_props']) for a in actors),1 if owner else 0)
    def test_mismatched_transfer_or_ground_blocks_encoding(self):
        for edit in ('ground','owner','action'):
            s=copy.deepcopy(self.story['scenes'][0])
            if edit=='ground':s['prop_tracks'][0]['states'][0]['ground']['x']+=.1
            elif edit=='owner':s['actors'][1]['x']+=.12
            else:s['actors'][1]['beats'][1]['action']='idle'
            with self.assertRaises(ValueError):validate_contacts(s,960,540)
            self.assertFalse(registry().preflight({'scenes':[s]})['ready_to_render'])
            with tempfile.TemporaryDirectory() as td:
                p=Path(td)/'story.json';p.write_text(json.dumps({'scenes':[s]}))
                with self.assertRaises(ValueError):read_story(p)
    def test_bad_schema_rejected_before_tts(self):
        for edit in ('missing','duplicate','unordered','bad_hand','static_owner','duplicate_track','bad_height'):
            t=copy.deepcopy(self.story);s=t['scenes'][0];tr=s['prop_tracks'][0]
            if edit=='missing':tr['states'][1]['actor']='missing'
            elif edit=='duplicate':s['actors'][1]['id']='mohan'
            elif edit=='unordered':tr['states'][2]['at']=.1
            elif edit=='bad_hand':tr['states'][1]['hand']='middle'
            elif edit=='static_owner':s['actors'][1]['asset']='ani_dog'
            elif edit=='duplicate_track':s['prop_tracks'].append(copy.deepcopy(tr))
            elif edit=='bad_height':tr['height']=.7
            self.assertFalse(registry().preflight(t)['ready_to_render'],edit)
    def test_posture_anchored_bones_mesh_and_actual_palm(self):
        for n,p in PROFILES.items():
            for action in sorted(capabilities(n)&POSTURE_ACTIONS):
                for amount in (0,6,12):
                    im,ov,area,_=pose_source(n,action,0,amount,0,0,held=('right',))
                    self.assertGreaterEqual(ov,.28);self.assertGreaterEqual(area,.18)
                    root=forward_point(n,p['size'][1],action,amount,p['neck'])
                    self.assertGreaterEqual(alpha_connected_fraction(im,root),.999)
                    for hand in ('left','right'):
                        orig=arm_joints(n,hand);pos=postured_arm_pose(n,action,0,amount/12,hand,hand=='right')
                        self.assertEqual(pos[0],forward_point(n,p['size'][1],action,amount,orig[0]))
                        for k in (0,1):self.assertAlmostEqual(length(sub(pos[k+1],pos[k])),length(sub(orig[k+1],orig[k])),places=6)
                    xy=grip_socket(n,p['size'][1],'right',action,0,amount,'right',('right',))
                    self.assertGreaterEqual(im.getpixel(xy)[3],128)
    def test_seat_capabilities_are_explicit(self):
        self.assertEqual({n for n in PROFILES if 'sit' in capabilities(n)},SEATED)
        for n in PROFILES:
            self.assertIn('walk',capabilities(n))
            if n not in SEATED:
                with self.assertRaises(ValueError):pose_source(n,'sit',0,12,0,0)
    def test_expression_changes_face_and_preserves_alpha(self):
        for n,p in PROFILES.items():
            self.assertEqual(set(registry().entry(n)['expressions']),expressions(n))
            for e in expressions(n)-{'neutral'}:
                a,_,_,_=pose_source(n,'talk',9,12,0,0,e)
                b,_,_,_=pose_source(n,'talk',9,12,0,0,'neutral')
                self.assertNotEqual(a.tobytes(),b.tobytes())
                self.assertGreaterEqual(alpha_connected_fraction(a,p['neck']),.999)
    def test_visual_sample_and_new_dialogue_preflight(self):
        for path in ('scripts/village-prop-story.json','scripts/village-prop-dialogue.json'):
            self.assertTrue(registry().preflight(read_story(ROOT/path))['ready_to_render'])
        s=self.story['scenes'][0]
        self.assertIsNotNone(ImageChops.difference(draw_frame(s,2,640,360),draw_frame(s,7.2,640,360)).getbbox())
