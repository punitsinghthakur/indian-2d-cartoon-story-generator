import copy,json,unittest,tempfile
from pathlib import Path
from PIL import ImageChops,ImageOps
from cartoon.catalog.asset_registry import registry,AssetRegistry,ROOT,read_json
from cartoon.rigs.village_rig import PROFILES,capabilities,pose_source,village_sprite,arm_pose,gait_offsets,source,ART_SHA256
from cartoon.story.choreography import directed_village_actor
from cartoon.rigs.rigging import alpha_connected_fraction,length,sub
from cartoon.scene.render import draw_frame
from cartoon.voice.voice_settings import voice_plan

class VillageRigTests(unittest.TestCase):
    def test_verified_capabilities_and_original_art(self):
        import hashlib
        r=registry()
        for name,p in PROFILES.items():
            a=r.entry(name);self.assertEqual(a['renderer'],'village_rig');self.assertEqual(set(a['actions']),capabilities(name));self.assertEqual(r.inspect(name)['status'],'ready')
            self.assertEqual(hashlib.sha256(r.safe_path(a['file']).read_bytes()).hexdigest(),ART_SHA256[name])
        self.assertEqual(sum('walk' in capabilities(n) for n in PROFILES),6)
    def test_gesture_cuff_connected_and_bones_preserved(self):
        for name,p in PROFILES.items():
            im,ov,area,dst=pose_source(name,'gesture',9,12,0,0)
            self.assertGreaterEqual(ov,.28);self.assertGreaterEqual(area,.18);self.assertGreaterEqual(alpha_connected_fraction(im,p['neck']),.999)
            self.assertEqual(dst[0],p['arm'][0]);self.assertGreater(length(sub(dst[2],p['arm'][2])),15)
            for i in (0,1):self.assertAlmostEqual(length(sub(dst[i+1],dst[i])),length(sub(p['arm'][i+1],p['arm'][i])),places=6)
    def test_walking_phase_has_stance_and_no_foldover(self):
        for name,p in PROFILES.items():
            if 'walk' not in capabilities(name):continue
            for q in (0,9,18,27):
                self.assertEqual(min(abs(y) for _,y in gait_offsets(p,q/36,1)),0)
                im,_,area,_=pose_source(name,'walk',q,12,0,0);self.assertGreaterEqual(area,.18)
    def test_mirrored_pose_anchor(self):
        for name in PROFILES:
            r,x,y=village_sprite(name,220,'right','gesture',9,12,0,0);l,X,Y=village_sprite(name,220,'left','gesture',9,12,0,0)
            self.assertEqual(x+X,r.width);self.assertEqual(y,Y);self.assertEqual(ImageOps.mirror(r).tobytes(),l.tobytes())
    def test_dialogue_drives_only_the_named_actor(self):
        actor={'asset':'char_kid_girl','id':'seema','x':.4,'y':.9,'height':.5,'action':'idle'}
        scene={'duration':3,'background':'bg_hut_interior','actors':[actor],'speech':[{'speaker':'seema','text':'नमस्ते','start':.2,'end':2}], '_speech_activity':[{'character':'seema','start':.2,'end':2,'envelope':[.8]*60,'hz':25}]}
        self.assertTrue(registry().preflight({'scenes':[scene]})['ready_to_render']);self.assertEqual(voice_plan({'scenes':[scene]})[0][0]['gender'],'female')
        self.assertEqual(directed_village_actor(actor,.6,scene,220,640)[5],'talk');self.assertEqual(directed_village_actor({**actor,'id':'other'},.6,scene,220,640)[5],'idle')
        a=draw_frame(scene,.6,640,360);b=draw_frame({**scene,'_speech_activity':[]},.6,640,360);self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
    def test_nonrigged_actions_and_wrong_translation_blocked(self):
        s=read_json(ROOT/'scripts/village-asset-showcase.json');s=copy.deepcopy(s);s['scenes'][0]['actors'][0].update(action='run')
        self.assertFalse(registry().preflight(s)['ready_to_render']);s['scenes'][0]['actors'][0].update(action='idle',end_x=.9)
        self.assertFalse(registry().preflight(s)['ready_to_render'])
    def test_wrong_art_rejected_before_render(self):
        import shutil
        name='char_kid_boy';r=registry();a=r.entry(name)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);dest=p/a['file'];dest.parent.mkdir(parents=True);img=source(name).copy();img.putpixel((10,10),(255,0,0,255));img.save(dest)
            manifest=p/'reg.json';manifest.write_text(json.dumps({'schema_version':1,'assets':[a]}));self.assertEqual(AssetRegistry(manifest,p).inspect(name)['status'],'invalid')

if __name__=='__main__':unittest.main()
